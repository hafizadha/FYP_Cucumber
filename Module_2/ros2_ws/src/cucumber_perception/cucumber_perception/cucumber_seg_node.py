#!/usr/bin/env python3
"""
cucumber_seg_node — Week 1 perception node (PLAN.md).

Subscribes to a colour image topic, runs the Module 1 YOLOv11-seg cucumber
model, keeps the single highest-confidence instance and publishes:

  * ``/cucumber/detections`` (``cucumber_msgs/CucumberDetection``) — one instance
  * ``/cucumber/vis_frame``  (``sensor_msgs/Image``)               — annotated BGR

Safety: when nothing is detected no ``CucumberDetection`` is published, so the
downstream controller has nothing to act on ("no grade result = no motion").

Week 1 scope only: detect + visualise. Stability gate, ROI analysis and grasp
computation are added in later weeks.
"""
from __future__ import annotations

import time

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from cucumber_msgs.msg import CucumberDetection, GradeResult

from cucumber_perception.module1 import ensure_module1_on_path


def resolve_default_weights() -> str:
    """Resolve the cucumber segmentation weights from Module_1/config.yaml."""
    ensure_module1_on_path()
    try:
        from config import load_config  # Module 1 config loader

        return str(load_config().paths.cucumber_seg)
    except Exception:
        return ""


class CucumberSegNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_seg_node")

        self.declare_parameter("color_topic", "/camera/color/image_raw")
        self.declare_parameter("weights", resolve_default_weights())
        self.declare_parameter("imgsz", 1024)
        self.declare_parameter("conf", 0.8)
        self.declare_parameter("iou", 0.7)
        self.declare_parameter("retina_masks", True)
        self.declare_parameter("process_rate_hz", 10.0)
        self.declare_parameter("device", "")
        self.declare_parameter("publish_roi", True)
        self.declare_parameter("roi_pad", 2)
        self.declare_parameter("publish_vis", False)
        self.declare_parameter("vis_rate_hz", 5.0)
        # Optional GPU saving: pause inference for this long after a grade is
        # published (arm is sorting). 0.0 = never pause (default, no timing change).
        self.declare_parameter("pause_after_grade_s", 0.0)
        # Scan latch: sort_controller publishes false on this topic while
        # SORTING so YOLO idles (no detections while the arm moves).
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")
        self.declare_parameter("scan_enabled", True)

        self._color_topic = self.get_parameter("color_topic").value
        self._weights = self.get_parameter("weights").value
        self._imgsz = int(self.get_parameter("imgsz").value)
        self._conf = float(self.get_parameter("conf").value)
        self._iou = float(self.get_parameter("iou").value)
        self._retina_masks = bool(self.get_parameter("retina_masks").value)
        self._rate_hz = float(self.get_parameter("process_rate_hz").value)
        self._device = self.get_parameter("device").value
        self._publish_roi = bool(self.get_parameter("publish_roi").value)
        self._roi_pad = int(self.get_parameter("roi_pad").value)
        self._publish_vis = bool(self.get_parameter("publish_vis").value)
        self._vis_rate_hz = float(self.get_parameter("vis_rate_hz").value)
        self._last_vis = 0.0
        self._latest_image: Image | None = None
        self._pause_after_grade_s = float(
            self.get_parameter("pause_after_grade_s").value
        )
        self._paused_until = 0.0
        self._scan_enable_topic = self.get_parameter("scan_enable_topic").value
        self._scan_enabled = bool(self.get_parameter("scan_enabled").value)

        # Module 1 mask cleaning (largest connected component + hole fill),
        # reused not copied. Falls back to the raw mask if unavailable.
        self._clean_mask = None
        try:
            ensure_module1_on_path()
            from mask_utils import clean_mask

            self._clean_mask = clean_mask
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(
                f"mask_utils.clean_mask unavailable ({exc}); ROI alpha uses raw mask."
            )

        # Empty weights (e.g. the YAML default) => resolve from Module_1/config.yaml.
        if not self._weights:
            self._weights = resolve_default_weights()

        if not self._weights:
            raise RuntimeError(
                "No YOLO weights resolved. Set the 'weights' parameter explicitly."
            )

        from ultralytics import YOLO  # lazy: keep non-inference runs light


        self._bridge = CvBridge()
        self.get_logger().info(f"Loading YOLOv11-seg weights: {self._weights}")
        self._model = YOLO(self._weights)
        self.get_logger().info(
            f"Model ready. device='{self._device or 'auto'}' imgsz={self._imgsz} "
            f"conf={self._conf} iou={self._iou} rate={self._rate_hz} Hz"
        )

        self._det_pub = self.create_publisher(
            CucumberDetection, "/cucumber/detections", 10
        )
        self._vis_pub = self.create_publisher(Image, "/cucumber/vis_frame", 1)
        self._sub = self.create_subscription(
            Image, self._color_topic, self._on_image,
            QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                       reliability=ReliabilityPolicy.BEST_EFFORT),
        )

        # Optional inference pause while the arm sorts (accuracy-neutral).
        if self._pause_after_grade_s > 0.0:
            self.create_subscription(
                GradeResult, "/cucumber/grade_result", self._on_grade, 10
            )

        # Scan latch: sort_controller publishes false during SORTING.
        self.create_subscription(
            Bool, self._scan_enable_topic, self._on_scan_enable, 10
        )

        if self._rate_hz > 0.0:
            self.create_timer(1.0 / self._rate_hz, self._process_latest)
        self.get_logger().info(f"Subscribed to colour topic: {self._color_topic}")

    # ── inference ─────────────────────────────────────────────────────────────

    def _on_grade(self, msg: GradeResult) -> None:
        self._paused_until = time.monotonic() + self._pause_after_grade_s

    def _on_scan_enable(self, msg: Bool) -> None:
        enabled = bool(msg.data)
        if enabled != self._scan_enabled:
            self.get_logger().info(
                f"Scan {'enabled' if enabled else 'disabled'} (sort latch)."
            )
        self._scan_enabled = enabled
        # A queued pre-sort image must not be reused after scanning resumes.
        self._latest_image = None

    def _on_image(self, msg: Image) -> None:
        if self._rate_hz <= 0.0:
            self._process_image(msg)
        elif self._scan_enabled:
            self._latest_image = msg

    def _process_latest(self) -> None:
        msg, self._latest_image = self._latest_image, None
        if msg is not None:
            self._process_image(msg)

    def _process_image(self, msg: Image) -> None:
        if not self._scan_enabled:
            return
        now = time.monotonic()
        if now < self._paused_until:
            return

        try:
            frame = self._bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"cv_bridge conversion failed: {exc}")
            return

        try:
            results = self._model.predict(
                source=frame,
                imgsz=self._imgsz,
                conf=self._conf,
                iou=self._iou,
                retina_masks=self._retina_masks,
                device=self._device or None,
                verbose=False,
            )
        except Exception as exc:  
            self.get_logger().error(f"YOLO inference failed: {exc}")
            return

        result = results[0]
        vis_period = 1.0 / self._vis_rate_hz if self._vis_rate_hz > 0 else 0.0
        if (self._publish_vis and self._vis_pub.get_subscription_count() > 0
                and time.monotonic() - self._last_vis >= vis_period):
            # Preview cadence is independent of inference; drawing every mask
            # at 15 Hz wastes work when the dashboard displays only 5 Hz.
            self._publish_vis_frame(result.plot(), msg.header)
            self._last_vis = time.monotonic()

        detections = self._extract_detections(result, frame, msg.header)
        if detections is None:
            return

        best_idx = int(np.argmax(detections["conf"]))
        detection = self._build_detection(
            detections, best_idx, frame, result, msg.header
        )
        if detection is not None:
            self._det_pub.publish(detection)

    def _extract_detections(self, result, frame: np.ndarray, header) -> dict | None:
        masks = getattr(result, "masks", None)
        boxes = getattr(result, "boxes", None)
        if masks is None or boxes is None or len(boxes) == 0:
            return None

        conf = boxes.conf.detach().cpu().numpy().astype(np.float32)
        mask_data = masks.data.detach().cpu().numpy()  # [n, hm, wm]
        return {"conf": conf, "masks": mask_data}

    def _build_detection(self, detections, idx, frame, result, header):
        h, w = frame.shape[:2]

        # Full-resolution binary mask for the chosen instance.
        mask_small = detections["masks"][idx]
        if mask_small.shape != (h, w):
            mask_small = cv2.resize(
                mask_small, (w, h), interpolation=cv2.INTER_NEAREST
            )
        mask_bool = mask_small > 0.5

        if self._clean_mask is not None:
            mask_bool = self._clean_mask(mask_bool)

        # ROI = the cucumber mask itself, not the detection box: crop to the
        # tight extent of the cleaned mask (plus a small margin).
        ys, xs = np.nonzero(mask_bool)
        if xs.size == 0:
            self.get_logger().warn("Mask empty after cleaning; no detection published.")
            return None

        pad = int(self._roi_pad)
        bx1 = max(0, int(xs.min()) - pad)
        bx2 = min(w, int(xs.max()) + 1 + pad)
        by1 = max(0, int(ys.min()) - pad)
        by2 = min(h, int(ys.max()) + 1 + pad)
        bw = bx2 - bx1
        bh = by2 - by1

        stamp = header.stamp
        instance_id = (
            f"{stamp.sec}_{stamp.nanosec}"
            if (stamp.sec or stamp.nanosec)
            else f"{self.get_clock().now().nanoseconds}"
        )

        # Build the CucumberDetection message
        out = CucumberDetection()
        out.header = header
        out.instance_id = instance_id
        out.confidence = float(detections["conf"][idx])
        out.image_width = int(w)
        out.image_height = int(h)
        out.bbox_x = bx1
        out.bbox_y = by1
        out.bbox_width = bw
        out.bbox_height = bh
        out.centroid_x = float(xs.mean())
        out.centroid_y = float(ys.mean())
        out.mask_area = int(xs.size)

        if self._publish_roi and bw > 0 and bh > 0:
            mask = mask_bool.astype(np.uint8) * 255
            crop_bgr = frame[by1:by2, bx1:bx2]
            crop_mask = mask[by1:by2, bx1:bx2]
            roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
            roi_bgra[:, :, 3] = crop_mask
            out.roi_width = int(bw)
            out.roi_height = int(bh)
            out.roi_bgra = roi_bgra.reshape(-1).tobytes()

        return out

    # ── publishing helpers ────────────────────────────────────────────────────

    def _publish_vis_frame(self, annotated: np.ndarray, header) -> None:
        vis = self._bridge.cv2_to_imgmsg(annotated, encoding="bgr8")
        vis.header = header
        self._vis_pub.publish(vis)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = None
    try:
        node = CucumberSegNode()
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
