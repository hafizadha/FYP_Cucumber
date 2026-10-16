#!/usr/bin/env python3
"""
cucumber_analysis_node — Week 2 perception (PLAN.md).

Subscribes to the single-instance ``/cucumber/detections`` stream produced by
``cucumber_seg_node`` and applies the Week 2 pipeline:

  DETECT (upstream) → STABILIZE → CROP (freeze) → ANALYZE → GRADE

* **STABILIZE** — :class:`StabilityGate`: crop only after ``settle_frames``
  consecutive frames with centroid displacement and mask-area change below
  ``settle_eps_centroid_px`` / ``settle_eps_area_frac``. Detection loss, a
  centroid jump, or a settle timeout resets the counter.
* **CROP** — the detection's ROI carried in the message is frozen and used
  directly (no re-crop from a live frame), so analysis sees the settled frame.
* **ANALYZE** — Module 1 reuse (imported, not copied): curvature + colour +
  defects.
* **GRADE** — ``assign_grade()`` fusion; publishes ``GradeResult``.

Also publishes the intermediate ``CurvatureResult`` / ``ColourResult`` /
``DefectResult`` for inspection.

``pick_xyz`` / ``pick_angle_rad`` are left at their zero placeholders — grasp
computation from depth is Week 3. A grade is latched after publishing and only
re-armed once the detection has been absent for ``rearm_gap_s`` (models the
sort_controller scan latch until it exists).
"""
from __future__ import annotations

import math
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import rclpy
import tf2_ros
from geometry_msgs.msg import PointStamped
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo
from std_msgs.msg import Bool
from tf2_geometry_msgs import do_transform_point

from cucumber_msgs.msg import (
    ColourResult,
    CucumberDetection,
    CurvatureResult,
    DefectResult,
    Depth3DResult,
    GradeResult,
)

from cucumber_perception.module1 import ensure_module1_on_path, repo_root
from cucumber_perception.readiness import ReadyPublisher
from cucumber_perception.stability import StabilityGate


def _as_uint8(seq) -> np.ndarray:
    """Zero-copy view of a uint8[] message field (falls back to a copy)."""
    try:
        return np.frombuffer(seq, dtype=np.uint8)
    except TypeError:
        return np.asarray(seq, dtype=np.uint8)


class CucumberAnalysisNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_analysis_node")

        self.declare_parameter("detections_topic", "/cucumber/detections")
        self.declare_parameter("depth_result_topic", "/cucumber/depth_result")
        # A depth result older than this (s) is treated as stale => no grasp.
        self.declare_parameter("grasp_max_age_s", 0.5)
        # Only attach a grasp when the depth point is in this arm frame; a
        # camera-frame fallback point must never be sent as pick_xyz.
        self.declare_parameter("grasp_frame", "base_link")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")
        self.declare_parameter("settle_frames", 5)
        self.declare_parameter("settle_eps_centroid_px", 5.0)
        self.declare_parameter("settle_eps_area_frac", 0.05)
        self.declare_parameter("settle_timeout_s", 3.0)
        self.declare_parameter("detection_lost_s", 0.3)
        self.declare_parameter("rearm_gap_s", 1.0)
        self.declare_parameter("load_defect_model", True)
        # Free the defect model (and its torch/CUDA memory) after this many
        # seconds without a grade. 0.0 = keep it resident.
        self.declare_parameter("defect_model_idle_unload_s", 30.0)
        self.declare_parameter("timer_rate_hz", 10.0)
        self.declare_parameter("save_output_images", True)
        self.declare_parameter("output_dir", "")
        # Latched readiness (analysis library imported); arm_home waits on it.
        self.declare_parameter("ready_topic", "/cucumber/analysis_node/ready")

        # ── fixed-Z-plane grasp (no depth stream needed) ──────────────────────
        # Compute the pick point by intersecting the pixel ray with a horizontal
        # plane at z = pick_z_fixed in the arm frame. This removes the dependency
        # on the depth camera entirely (the reference waste_sorting flow).
        self.declare_parameter("camera_info_topic", "/camera/color/camera_info")
        self.declare_parameter("camera_frame", "camera_color_optical_frame")
        self.declare_parameter("target_frame", "base_link")
        self.declare_parameter("use_fixed_pick_z", True)
        self.declare_parameter("pick_z_fixed", 0.21)
        self.declare_parameter("tf_timeout_s", 0.2)

        self._camera_info_topic = str(
            self.get_parameter("camera_info_topic").value
        )
        self._camera_frame = str(self.get_parameter("camera_frame").value)
        self._target_frame = str(self.get_parameter("target_frame").value).strip()
        self._use_fixed_z = bool(self.get_parameter("use_fixed_pick_z").value)
        self._pick_z_fixed = float(self.get_parameter("pick_z_fixed").value)
        self._tf_timeout = float(self.get_parameter("tf_timeout_s").value)
        self._fx = self._fy = self._cx = self._cy = None
        # The Orbbec image headers use short frames ("color_optical_frame");
        # TF publishes the namespaced ones ("camera_color_optical_frame").
        self._frame_alias = {
            "color_optical_frame": "camera_color_optical_frame",
            "depth_optical_frame": "camera_depth_optical_frame",
            "camera_color_optical_frame": "camera_color_optical_frame",
        }

        self._ready_topic = str(self.get_parameter("ready_topic").value)
        # Advertise readiness before the (heavier) analysis-library imports so
        # the arm's discovery window sees it; publish True once ready below.
        self._ready = ReadyPublisher(self, self._ready_topic)
        # TF for pixel-ray -> base_link (fixed-Z grasp).
        self._tf_buffer = tf2_ros.Buffer()
        self._tf_listener = tf2_ros.TransformListener(self._tf_buffer, self)
        self._tf_warned = False
        self._detections_topic = self.get_parameter("detections_topic").value
        self._depth_result_topic = self.get_parameter("depth_result_topic").value
        self._grasp_max_age_s = float(self.get_parameter("grasp_max_age_s").value)
        self._grasp_frame = str(self.get_parameter("grasp_frame").value)
        self._scan_enable_topic = self.get_parameter("scan_enable_topic").value
        settle_frames = int(self.get_parameter("settle_frames").value)
        eps_centroid = float(self.get_parameter("settle_eps_centroid_px").value)
        eps_area = float(self.get_parameter("settle_eps_area_frac").value)
        timeout_s = float(self.get_parameter("settle_timeout_s").value)
        self._detection_lost_s = float(self.get_parameter("detection_lost_s").value)
        self._rearm_gap_s = float(self.get_parameter("rearm_gap_s").value)
        load_defect_model = bool(self.get_parameter("load_defect_model").value)
        self._defect_model_idle_unload_s = float(
            self.get_parameter("defect_model_idle_unload_s").value
        )
        timer_rate = float(self.get_parameter("timer_rate_hz").value)
        if timer_rate <= 0.0:
            timer_rate = 10.0

        # ── inspection output (grade-analysis images for review) ──────────────
        self._save_images = bool(self.get_parameter("save_output_images").value)
        out_dir = str(self.get_parameter("output_dir").value).strip()
        if out_dir:
            self._output_dir = Path(out_dir).expanduser()
        else:
            root = repo_root()
            self._output_dir = (
                root / "Module_2" / "output" / "grading"
                if root is not None
                else Path.home() / "agrobot_grading_output"
            )
        if self._save_images:
            self._output_dir.mkdir(parents=True, exist_ok=True)

        self._gate = StabilityGate(
            required_frames=settle_frames,
            eps_centroid_px=eps_centroid,
            eps_area_frac=eps_area,
            timeout_s=timeout_s,
        )

        # ── Module 1 analysis library (imported, not copied) ──────────────────
        # Imported lazily/fault-tolerantly: curvature needs scikit-image, defects
        # need supervision. When a dependency is missing the node still runs and
        # simply reports that criterion as UNKNOWN (grading adds the
        # incomplete_analysis flag) instead of crashing at startup.
        ensure_module1_on_path()

        # Headless-safe plotting for saved curvature storyboards (must precede
        # the curvature_analysis import, which pulls in matplotlib.pyplot).
        try:
            import matplotlib

            matplotlib.use("Agg")
        except Exception:  # noqa: BLE001
            pass

        self._assign_grade = self._import_attr("grading", "assign_grade")
        self._grade_cucumber = self._import_attr("color_analysis", "grade_cucumber")
        self._analyze_mask = self._import_attr("curvature_analysis", "analyze_mask")
        self._plot_step_by_step = self._import_attr(
            "curvature_analysis", "plot_step_by_step"
        )
        self._color_overlay = self._import_attr(
            "color_analysis", "color_zone_overlay_bgr"
        )

        if self._assign_grade is None:
            raise RuntimeError(
                "Module 1 grading.py could not be imported; check Module_1/."
            )

        # Defect stack (supervision + ultralytics + torch, ~700 MB resident) is
        # imported and loaded lazily on the first grade, then unloaded on idle.
        self._load_defect_model = load_defect_model
        self._analyze_defects = None
        self._defect_model = None
        self._defect_model_loader = None
        self._defect_model_last_used = 0.0
        self._defect_lock = threading.Lock()
        if load_defect_model:
            self.get_logger().info(
                "Defect stack preloaded in the background at startup."
            )

        # ── state ─────────────────────────────────────────────────────────────
        self._latched = False
        self._last_detection = 0.0
        # Freshest depth result: dict(x, y, z, tilt, frame, instance_id, t).
        self._last_depth: dict | None = None
        # Where the last grasp point came from ("depth" | "plane" | "").
        self._grasp_source = ""
        # Scan latch mirrored from sort_controller.
        self._scan_enabled = True

        # ── ROS I/O ───────────────────────────────────────────────────────────
        self._curv_pub = self.create_publisher(
            CurvatureResult, "/cucumber/curvature_result", 10
        )
        self._color_pub = self.create_publisher(
            ColourResult, "/cucumber/colour_result", 10
        )
        self._defect_pub = self.create_publisher(
            DefectResult, "/cucumber/defect_result", 10
        )
        self._grade_pub = self.create_publisher(
            GradeResult, "/cucumber/grade_result", 10
        )
        self._sub = self.create_subscription(
            CucumberDetection, self._detections_topic, self._on_detection, 10
        )
        # Intrinsics for the fixed-Z pixel-ray projection.
        self.create_subscription(
            CameraInfo, self._camera_info_topic, self._on_camera_info,
            qos_profile_sensor_data,
        )
        # Grasp source: the depth node's base-frame 3D point (Week 3).
        self._depth_sub = self.create_subscription(
            Depth3DResult, self._depth_result_topic, self._on_depth_result, 10
        )
        # Mirror the sort latch so in-flight detections can't trigger a grade
        # while the arm is sorting (belt-and-braces with the seg-node latch).
        self._scan_sub = self.create_subscription(
            Bool, self._scan_enable_topic, self._on_scan_enable, 10
        )
        self.create_timer(1.0 / timer_rate, self._on_timer)

        self.get_logger().info(
            "Analysis ready: settle_frames=%d eps_centroid=%.1fpx "
            "eps_area=%.3f timeout=%.1fs (topic %s)"
            % (
                settle_frames,
                eps_centroid,
                eps_area,
                timeout_s,
                self._detections_topic,
            )
        )
        if self._save_images:
            self.get_logger().info(
                f"Saving grade-analysis images to: {self._output_dir}"
            )

        # Readiness: the analysis library is imported and the node can grade.
        self._ready.set_ready(True)

        # Preload the (heavy) defect model in the background so it is ready
        # before the first cucumber, without delaying readiness/scanning.
        if load_defect_model:
            threading.Thread(target=self._warmup_defect_model, daemon=True).start()

    def _warmup_defect_model(self) -> None:
        self.get_logger().info("Preloading defect segmentation model in background...")
        try:
            self._ensure_defect_model()
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"Defect model preload failed: {exc}")

    # ── detection stream ──────────────────────────────────────────────────────

    def _on_detection(self, msg: CucumberDetection) -> None:
        now = time.monotonic()
        self._last_detection = now

        if not self._scan_enabled or self._latched:
            return

        parsed = self._parse(msg)
        if parsed is None:
            # Empty / malformed detection resets the settle counter.
            self._gate.reset()
            return

        centroid, area, roi = parsed
        if not self._gate.update(centroid, area, now):
            return

        self._run_analysis(msg, roi)
        self._gate.reset()
        self._latched = True  # wait for the cucumber to leave before re-grading

    def _on_camera_info(self, msg: CameraInfo) -> None:
        if self._fx is None:
            self._fx = float(msg.k[0])
            self._fy = float(msg.k[4])
            self._cx = float(msg.k[2])
            self._cy = float(msg.k[5])
            self.get_logger().info(
                f"Intrinsics: fx={self._fx:.2f} fy={self._fy:.2f} "
                f"cx={self._cx:.2f} cy={self._cy:.2f}"
            )

    def _lookup(self, target: str, source: str, stamp):
        """TF lookup with a stamped attempt then a latest-time fallback."""
        try:
            return self._tf_buffer.lookup_transform(
                target, source, stamp, timeout=Duration(seconds=self._tf_timeout)
            )
        except Exception:  # noqa: BLE001
            try:
                return self._tf_buffer.lookup_transform(
                    target, source, Time(),
                    timeout=Duration(seconds=self._tf_timeout),
                )
            except Exception as exc:  # noqa: BLE001
                if not self._tf_warned:
                    self.get_logger().warn(
                        f"No TF {source} -> {target} ({exc}); fixed-Z grasp off."
                    )
                    self._tf_warned = True
                return None

    def _pixel_to_base_on_plane(
        self, u: float, v: float, stamp, src_frame: str
    ):
        """Intersect the pixel ray with the plane z=pick_z_fixed in target_frame.

        Returns ``(x, y, z)`` in ``target_frame`` or ``None``. No depth needed.
        """
        if self._fx is None or not self._target_frame:
            return None
        if not src_frame:
            src_frame = self._camera_frame

        xn = (float(u) - self._cx) / self._fx
        yn = (float(v) - self._cy) / self._fy

        p0 = PointStamped()
        p0.header.frame_id = src_frame
        p0.header.stamp = stamp
        p0.point.x = p0.point.y = p0.point.z = 0.0

        p1 = PointStamped()
        p1.header.frame_id = src_frame
        p1.header.stamp = stamp
        p1.point.x = xn
        p1.point.y = yn
        p1.point.z = 1.0

        tf = self._lookup(self._target_frame, src_frame, stamp)
        if tf is None:
            return None
        o = do_transform_point(p0, tf).point
        q = do_transform_point(p1, tf).point

        dz = float(q.z - o.z)
        if abs(dz) < 1e-6:
            return None
        s = (self._pick_z_fixed - float(o.z)) / dz
        if s <= 0.0:
            return None
        return (
            float(o.x + s * (q.x - o.x)),
            float(o.y + s * (q.y - o.y)),
            float(self._pick_z_fixed),
        )

    def _on_depth_result(self, msg: Depth3DResult) -> None:
        self._last_depth = {
            "x": float(msg.centroid_xyz.x),
            "y": float(msg.centroid_xyz.y),
            "z": float(msg.centroid_xyz.z),
            "tilt": float(msg.tilt_angle_rad),
            "frame": msg.header.frame_id,
            "instance_id": msg.instance_id,
            "t": time.monotonic(),
        }

    def _on_scan_enable(self, msg: Bool) -> None:
        enabled = bool(msg.data)
        if enabled == self._scan_enabled:
            return
        self._scan_enabled = enabled
        if not enabled:
            # Perception paused for a sort: drop settle/latch state so the next
            # cucumber starts clean.
            self._gate.reset()
            self._latched = False
        self.get_logger().info(
            f"Scan {'enabled' if enabled else 'disabled'}."
        )

    def _fresh_grasp(self) -> dict | None:
        """Latest depth result if it is recent enough to be the grasp target."""
        d = self._last_depth
        if d is None:
            return None
        if (time.monotonic() - d["t"]) > self._grasp_max_age_s:
            return None
        # The point must be in the arm frame — a camera-frame fallback point
        # would otherwise be sent as pick_xyz and drive the arm to a wrong place.
        if self._grasp_frame and d["frame"] != self._grasp_frame:
            return None
        # Guard against an all-zero (unresolved) base-frame point.
        if abs(d["x"]) < 1e-9 and abs(d["y"]) < 1e-9 and abs(d["z"]) < 1e-9:
            return None
        return d

    def _on_timer(self) -> None:
        now = time.monotonic()
        gap = now - self._last_detection

        if not self._latched and self._gate.tracking and gap > self._detection_lost_s:
            # Detection lost while settling → counter resets (PLAN.md).
            self._gate.reset()
            self.get_logger().debug("Detection lost; settle counter reset.")

        if self._latched and gap > self._rearm_gap_s:
            self._latched = False
            self._gate.reset()
            self.get_logger().info("Re-armed; waiting for the next cucumber.")

        self._maybe_unload_defect_model(now)

    # ── defect model lifecycle ────────────────────────────────────────────────

    def _ensure_defect_model(self):
        """Import + load the defect model on first use; return it (or None)."""
        with self._defect_lock:
            if self._defect_model is not None:
                return self._defect_model
            if not self._load_defect_model:
                return None

            if self._analyze_defects is None:
                # Deferred import: pulling defect_analysis in also imports torch.
                self._analyze_defects = self._import_attr(
                    "defect_analysis", "analyze_defects"
                )
                if self._analyze_defects is None:
                    self._load_defect_model = False
                    return None
                self._defect_model_loader = self._import_attr(
                    "defect_analysis", "get_defect_model"
                )

            if self._defect_model_loader is None:
                return None
            try:
                self._defect_model = self._defect_model_loader()
                self.get_logger().info("Defect segmentation model loaded.")
            except Exception as exc:  # noqa: BLE001
                self.get_logger().warn(
                    f"Defect model unavailable ({exc}); defects set UNKNOWN."
                )
                self._load_defect_model = False
            return self._defect_model

    def _maybe_unload_defect_model(self, now: float) -> None:
        with self._defect_lock:
            if (
                self._defect_model is not None
                and self._defect_model_idle_unload_s > 0.0
                and (now - self._defect_model_last_used) > self._defect_model_idle_unload_s
            ):
                self._defect_model = None
                try:
                    import torch

                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                except Exception:  # noqa: BLE001
                    pass
                self.get_logger().info(
                    "Defect model unloaded after idle "
                    f"({self._defect_model_idle_unload_s:.0f}s); memory freed."
                )

    # ── helpers ───────────────────────────────────────────────────────────────

    def _import_attr(self, module: str, attr: str):
        """Import ``attr`` from a Module 1 module, warning (and returning None)
        if the module or one of its optional dependencies is unavailable."""
        try:
            mod = __import__(module)
            return getattr(mod, attr)
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(
                f"Could not import {module}.{attr} ({exc}); "
                "this criterion will be reported as UNKNOWN."
            )
            return None

    def _parse(self, msg: CucumberDetection):
        """Return ``(centroid, area, roi_bgra)`` or ``None`` if unusable."""
        w, h = int(msg.image_width), int(msg.image_height)
        if w <= 0 or h <= 0:
            return None

        area = int(msg.mask_area)
        if area <= 0:
            return None
        centroid = (float(msg.centroid_x), float(msg.centroid_y))

        roi = None
        rw, rh = int(msg.roi_width), int(msg.roi_height)
        if rw > 0 and rh > 0:
            raw = _as_uint8(msg.roi_bgra)
            if raw.size == rw * rh * 4:
                roi = raw.reshape(rh, rw, 4).copy()

        return centroid, area, roi

    def _run_analysis(self, msg: CucumberDetection, roi: np.ndarray | None) -> None:
        if roi is None:
            self.get_logger().warn(
                "Settled detection carried no ROI (publish_roi=false?); skipping."
            )
            return

        header = msg.header
        conf = float(msg.confidence)
        crop_bgr = np.ascontiguousarray(roi[:, :, :3])
        crop_mask = roi[:, :, 3] > 0

        curv_metrics = None
        curv_cat = "UNKNOWN"
        curv_ratio = math.nan
        spine_len = math.nan
        if self._analyze_mask is None:
            self.get_logger().warn("Curvature analysis unavailable; set UNKNOWN.")
        else:
            try:
                curv_metrics = self._analyze_mask(crop_mask, roi_bgr=crop_bgr)
                curv_cat = curv_metrics.category
                curv_ratio = float(curv_metrics.ratio)
                spine_len = float(curv_metrics.spine_length)
            except Exception as exc:  # noqa: BLE001
                self.get_logger().warn(f"Curvature analysis failed: {exc}")

        color_grade = "UNKNOWN"
        green_pct = yellow_pct = glare_pct = math.nan
        if self._grade_cucumber is None:
            self.get_logger().warn("Colour analysis unavailable; set UNKNOWN.")
        else:
            try:
                color = self._grade_cucumber(np.ascontiguousarray(roi))
                color_grade = color["grade"]
                green_pct = float(color["green_pct"])
                yellow_pct = float(color["yellow_pct"])
                glare_pct = float(color["glare_pct"])
            except ValueError as exc:
                self.get_logger().warn(f"Colour analysis rejected: {exc}")

        # Module 1 analyze_defects() scoring logic is unchanged; include_vis only
        # attaches the annotated render so the defect overlay can be saved.
        defect_vis = None
        defect_model = self._ensure_defect_model()
        if defect_model is not None:
            defects = self._analyze_defects(
                crop_bgr, crop_mask, defect_model,
                include_vis=self._save_images,
            )
            defects_cat = defects["category"]
            rot_pct = float(defects["rot_pct"])
            scar_pct = float(defects["scar_pct"])
            defect_vis = defects.get("vis")
            self._defect_model_last_used = time.monotonic()
        else:
            defects_cat = "UNKNOWN"
            rot_pct = scar_pct = math.nan

        grade, flags = self._assign_grade(curv_cat, color_grade, defects_cat, conf)

        self._publish_curvature(header, msg.instance_id, curv_ratio, spine_len, curv_cat)
        self._publish_colour(
            header, msg.instance_id, yellow_pct, green_pct, glare_pct, color_grade
        )
        self._publish_defect(
            header, msg.instance_id, rot_pct, scar_pct, defects_cat
        )
        self._publish_grade(
            header, msg.instance_id, grade, conf, flags,
            float(msg.centroid_x), float(msg.centroid_y),
        )

        self.get_logger().info(
            "Grade %s (conf %.2f) — curvature=%s colour=%s defects=%s "
            "grasp=%s flags=[%s]"
            % (
                grade, conf, curv_cat, color_grade, defects_cat,
                self._grasp_source or "none", ", ".join(flags),
            )
        )

        self._save_outputs(
            instance_id=msg.instance_id,
            roi=roi,
            crop_bgr=crop_bgr,
            crop_mask=crop_mask,
            curv_metrics=curv_metrics,
            defect_vis=defect_vis,
            grade=grade,
            conf=conf,
            flags=flags,
            curv_cat=curv_cat,
            curv_ratio=curv_ratio,
            spine_len=spine_len,
            color_grade=color_grade,
            green_pct=green_pct,
            yellow_pct=yellow_pct,
            glare_pct=glare_pct,
            defects_cat=defects_cat,
            rot_pct=rot_pct,
            scar_pct=scar_pct,
        )

    # ── inspection output ─────────────────────────────────────────────────────

    def _save_outputs(self, **fields) -> None:
        """Write the grade-analysis images + summary for one graded cucumber.

        Never raises: any failure is logged and grading continues. Layout::

            <output_dir>/<instance_id>/
                roi.png  curvature.png  colour_zones.png  defects.png  summary.txt
        """
        if not self._save_images:
            return
        try:
            instance_id = str(fields["instance_id"])
            out_dir = self._output_dir / instance_id
            out_dir.mkdir(parents=True, exist_ok=True)

            roi = fields["roi"]
            crop_bgr = fields["crop_bgr"]
            cv2.imwrite(str(out_dir / "roi.png"), crop_bgr)

            curv_metrics = fields["curv_metrics"]
            if curv_metrics is not None and self._plot_step_by_step is not None:
                self._plot_step_by_step(
                    curv_metrics, save_path=out_dir / "curvature.png"
                )

            if self._color_overlay is not None:
                try:
                    overlay = self._color_overlay(np.ascontiguousarray(roi))
                    cv2.imwrite(str(out_dir / "colour_zones.png"), overlay)
                except Exception as exc:  # noqa: BLE001
                    self.get_logger().warn(f"Colour overlay save failed: {exc}")

            defect_vis = fields["defect_vis"]
            if defect_vis is not None:
                cv2.imwrite(str(out_dir / "defects.png"), defect_vis)

            def _fmt(v):
                return "nan" if isinstance(v, float) and math.isnan(v) else v

            lines = [
                f"instance_id: {instance_id}",
                f"grade: {fields['grade']}",
                f"confidence: {float(fields['conf']):.4f}",
                f"flags: {', '.join(fields['flags']) or '-'}",
                "",
                f"curvature_category: {fields['curv_cat']}",
                f"curvature_ratio: {_fmt(fields['curv_ratio'])}",
                f"spine_length_px: {_fmt(fields['spine_len'])}",
                f"colour_grade: {fields['color_grade']}",
                f"green_pct: {_fmt(fields['green_pct'])}",
                f"yellow_pct: {_fmt(fields['yellow_pct'])}",
                f"glare_pct: {_fmt(fields['glare_pct'])}",
                f"defects_category: {fields['defects_cat']}",
                f"rot_pct: {_fmt(fields['rot_pct'])}",
                f"scar_pct: {_fmt(fields['scar_pct'])}",
            ]
            (out_dir / "summary.txt").write_text("\n".join(lines) + "\n")

            self.get_logger().info(f"Saved grade-analysis output: {out_dir}")
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"Failed to save grade-analysis output: {exc}")

    # ── publishing ────────────────────────────────────────────────────────────

    def _publish_curvature(self, header, instance_id, ratio, spine_len, category):
        out = CurvatureResult()
        out.header = header
        out.instance_id = instance_id
        out.ratio = float(ratio)
        out.spine_length_px = float(spine_len)
        out.category = category
        self._curv_pub.publish(out)

    def _publish_colour(self, header, instance_id, yellow, green, glare, grade):
        out = ColourResult()
        out.header = header
        out.instance_id = instance_id
        out.yellow_pct = float(yellow)
        out.green_pct = float(green)
        out.glare_pct = float(glare)
        out.grade = grade
        self._color_pub.publish(out)

    def _publish_defect(self, header, instance_id, rot, scar, category):
        out = DefectResult()
        out.header = header
        out.instance_id = instance_id
        out.rot_present = bool(rot == rot and rot > 0.0)
        out.rot_pct = float(rot)
        out.scar_pct = float(scar)
        out.category = category
        self._defect_pub.publish(out)

    def _publish_grade(self, header, instance_id, grade, conf, flags, u, v):
        out = GradeResult()
        out.header = header
        out.instance_id = instance_id
        out.grade = grade
        out.confidence = float(conf)
        out.flags = list(flags)

        # Grasp target: prefer a fresh base-frame depth point; otherwise derive
        # it from the pixel ray intersected with the fixed-Z plane (no depth).
        pick = None
        grasp = self._fresh_grasp()
        if grasp is not None:
            pick = (grasp["x"], grasp["y"], grasp["z"])
            out.pick_angle_rad = float(grasp["tilt"])
            self._grasp_source = "depth"
        elif self._use_fixed_z:
            raw = (header.frame_id or "").strip()
            src = self._frame_alias.get(raw, raw) or self._camera_frame
            pick = self._pixel_to_base_on_plane(u, v, header.stamp, src)
            out.pick_angle_rad = 0.0
            if pick is not None:
                self._grasp_source = "plane"

        if pick is not None:
            out.pick_xyz.x = float(pick[0])
            out.pick_xyz.y = float(pick[1])
            out.pick_xyz.z = float(pick[2])
        else:
            # No 3D point at all => no grasp target. sort_controller must not move.
            out.pick_xyz.x = out.pick_xyz.y = out.pick_xyz.z = 0.0
            out.pick_angle_rad = 0.0
            out.flags.append("no_grasp")
            self.get_logger().warn(
                "No usable grasp: no depth point and fixed-Z projection failed "
                "(check camera_info + TF camera->base_link) -> pick_xyz=0."
            )
        self._grade_pub.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = CucumberAnalysisNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
