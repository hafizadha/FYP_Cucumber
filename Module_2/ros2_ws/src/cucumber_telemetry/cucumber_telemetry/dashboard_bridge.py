#!/usr/bin/env python3
"""ROS observation -> HTTP API for the cucumber dashboard.

The dashboard polls GET /health, /records, /analytics and /media/live.jpg.
Grading records and inspection images are persisted in SQLite. Settings and
record deletion remain available via their existing REST endpoints.
ROS callbacks never wait for browser requests.
"""
from __future__ import annotations

import mimetypes
import socket
import threading
import time
from pathlib import Path

import cv2
import numpy as np
import rclpy
import uvicorn
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import QoSProfile, qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from cucumber_msgs.msg import (
    ColourResult,
    CucumberDetection,
    CurvatureResult,
    DefectResult,
    GradeResult,
)

from cucumber_telemetry.analytics import compute_analytics
from cucumber_telemetry.records import (
    ARM_GRADING,
    ARM_IDLE,
    ARM_SORTING,
    build_record,
    iso_from_stamp,
)
from cucumber_telemetry.storage import RecordStore
from cucumber_telemetry.thresholds import load_thresholds, save_thresholds


DEFAULT_LIVE_FRAME_TOPIC = "/cucumber/vis_frame"
LIVE_FRAME_MAX_AGE_S = 4.0


def _is_raw_image_topic(topic: str) -> bool:
    """True for an unmodified camera stream, false for inference overlays."""
    name = topic.rstrip("/").rsplit("/", 1)[-1].lower()
    return name.endswith("image_raw") and "vis" not in name


def _select_live_frame_topic(configured: str) -> str:
    """Use the segmentation preview by default and allow raw camera overrides."""
    topic = configured.strip()
    if _is_raw_image_topic(topic):
        return topic
    return DEFAULT_LIVE_FRAME_TOPIC


def _find_repo_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "Module_1" / "scripts" / "config.py").is_file():
            return parent
    return None


def _detect_public_ip() -> str:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return ""
    finally:
        sock.close()


def _imgmsg_to_bgr(msg: Image) -> np.ndarray | None:
    try:
        from cv_bridge import CvBridge

        return CvBridge().imgmsg_to_cv2(msg, desired_encoding="bgr8")
    except Exception:  # noqa: BLE001  (fall back to a manual decode)
        pass

    h, w = int(msg.height), int(msg.width)
    enc = (msg.encoding or "").lower()
    try:
        if enc in ("bgr8", "8uc3"):
            return np.frombuffer(msg.data, np.uint8).reshape(h, w, 3).copy()
        if enc == "rgb8":
            arr = np.frombuffer(msg.data, np.uint8).reshape(h, w, 3)
            return arr[:, :, ::-1].copy()
        if enc == "bgra8":
            arr = np.frombuffer(msg.data, np.uint8).reshape(h, w, 4)
            return arr[:, :, :3].copy()
    except Exception:  # noqa: BLE001
        return None
    return None


class DashboardBridge(Node):
    def __init__(self) -> None:
        super().__init__("dashboard_bridge")

        # Server
        self.declare_parameter("bind_host", "0.0.0.0")
        self.declare_parameter("http_port", 8000)
        # Empty => auto-detect the robot's primary IP for absolute image URLs.
        self.declare_parameter("public_host", "")
        self.declare_parameter("cors_origins", ["*"])
        self.declare_parameter("history_max", 200)
        self.declare_parameter("jpeg_quality", 70)
        self.declare_parameter("preview_max_width", 640)
        self.declare_parameter("frame_throttle_hz", 15.0)
        self.declare_parameter("detection_stale_s", 2.0)

        # Topics
        self.declare_parameter("live_frame_topic", DEFAULT_LIVE_FRAME_TOPIC)
        self.declare_parameter("detections_topic", "/cucumber/detections")
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("curvature_topic", "/cucumber/curvature_result")
        self.declare_parameter("colour_topic", "/cucumber/colour_result")
        self.declare_parameter("defect_topic", "/cucumber/defect_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")

        # Storage
        # Empty => resolve under the repository (Module_2/output/...).
        self.declare_parameter("analysis_output_dir", "")
        # Empty => <repo>/Module_2/output/cucumber.db.
        self.declare_parameter("database_path", "")
        self.declare_parameter("config_path", "")
        self.declare_parameter("record_id_prefix", "cuke")

        self._bind_host = str(self.get_parameter("bind_host").value)
        self._http_port = int(self.get_parameter("http_port").value)
        self._jpeg_quality = int(self.get_parameter("jpeg_quality").value)
        self._preview_max_width = int(self.get_parameter("preview_max_width").value)
        self._history_max = int(self.get_parameter("history_max").value)
        self._frame_period = (
            1.0 / float(self.get_parameter("frame_throttle_hz").value)
            if float(self.get_parameter("frame_throttle_hz").value) > 0.0
            else 0.0
        )
        self._detection_stale_s = float(self.get_parameter("detection_stale_s").value)
        self._id_prefix = str(self.get_parameter("record_id_prefix").value)
        self._cors = list(self.get_parameter("cors_origins").value)

        configured_topic = str(self.get_parameter("live_frame_topic").value)
        self._live_frame_topic = _select_live_frame_topic(configured_topic)
        if self._live_frame_topic != configured_topic.strip():
            self.get_logger().warn(
                f"Unsupported live_frame_topic='{configured_topic}'; "
                f"using '{self._live_frame_topic}' instead."
            )

        repo = _find_repo_root()
        public_host = str(self.get_parameter("public_host").value).strip()
        self._public_host = public_host or _detect_public_ip() or "localhost"

        config_path = str(self.get_parameter("config_path").value).strip()
        if config_path:
            self._config_path = Path(config_path).expanduser()
        elif repo is not None:
            self._config_path = repo / "Module_1" / "config.yaml"
        else:
            self._config_path = Path.cwd() / "Module_1" / "config.yaml"

        out_dir = str(self.get_parameter("analysis_output_dir").value).strip()
        self._analysis_dir = (
            Path(out_dir).expanduser()
            if out_dir
            else (repo / "Module_2" / "output" / "grading" if repo else Path.home() / "cucumber_grading_output")
        )
        db_path = str(self.get_parameter("database_path").value).strip()
        self._db_path = (
            Path(db_path).expanduser()
            if db_path
            else (
                repo / "Module_2" / "output" / "cucumber.db"
                if repo
                else Path.home() / "cucumber_dashboard.db"
            )
        )
        self._store = RecordStore(self._db_path)

        # State
        self._lock = threading.Lock()
        self._curv: dict[str, dict] = {}
        self._colour: dict[str, dict] = {}
        self._defect: dict[str, dict] = {}
        self._live_frame: np.ndarray | None = None
        self._live_frame_at = 0.0
        self._live_frame_seq = 0
        self._live_jpeg: bytes | None = None
        self._live_jpeg_seq = -1
        self._live_jpeg_lock = threading.Lock()
        self._latest_grade_id: str | None = None
        self._arm_status = ARM_IDLE
        self._instance_ids: list[str] = []
        self._last_detection = 0.0
        self._next_frame_at = 0.0

        # Subscriptions
        # Keep camera receipt runnable while the default group saves a grade.
        self._camera_callbacks = MutuallyExclusiveCallbackGroup()
        self.create_subscription(
            Image, self._live_frame_topic,
            self._on_live_frame, QoSProfile(
                depth=1, reliability=qos_profile_sensor_data.reliability,
            ),
            callback_group=self._camera_callbacks,
        )
        self.create_subscription(
            CucumberDetection, str(self.get_parameter("detections_topic").value),
            self._on_detection, 10,
        )
        self.create_subscription(
            CurvatureResult, str(self.get_parameter("curvature_topic").value),
            self._on_curvature, 10,
        )
        self.create_subscription(
            ColourResult, str(self.get_parameter("colour_topic").value),
            self._on_colour, 10,
        )
        self.create_subscription(
            DefectResult, str(self.get_parameter("defect_topic").value),
            self._on_defect, 10,
        )
        self.create_subscription(
            GradeResult, str(self.get_parameter("grade_topic").value),
            self._on_grade, 10,
        )
        self.create_subscription(
            Bool, str(self.get_parameter("scan_enable_topic").value),
            self._on_scan, 10,
        )

        self.create_timer(1.0, self._tick)

        self._app = self._create_app()
        self._start_server()
        self.get_logger().info(
            f"dashboard_bridge up: REST http://{self._bind_host}:{self._http_port} "
            f"| public http://{self._public_host}:{self._http_port} "
            f"| live feed {self._live_frame_topic}"
        )
        if repo is None:
            self.get_logger().warn(
                "repository root not found; using home-directory output paths."
            )

    # ROS callbacks

    def _on_live_frame(self, msg: Image) -> None:
        now = time.monotonic()
        # Throttle before allocating/converting the full image.
        # HTTP viewers share the cached JPEG for each frame.
        with self._lock:
            # Allow slight arrival jitter when the input matches the preview rate.
            if now + 0.1 * self._frame_period < self._next_frame_at:
                return
        frame = _imgmsg_to_bgr(msg)
        if frame is None:
            return
        with self._lock:
            self._live_frame = frame
            self._live_frame_at = now
            self._live_frame_seq += 1
            self._next_frame_at = max(self._next_frame_at, now) + self._frame_period

    def _on_detection(self, msg: CucumberDetection) -> None:
        with self._lock:
            self._instance_ids = [str(msg.instance_id)] if msg.instance_id else []
            self._last_detection = time.monotonic()

    def _on_curvature(self, msg: CurvatureResult) -> None:
        with self._lock:
            self._curv[str(msg.instance_id)] = {
                "ratio": float(msg.ratio),
                "category": str(msg.category),
                "spine_length_px": float(msg.spine_length_px),
            }

    def _on_colour(self, msg: ColourResult) -> None:
        with self._lock:
            self._colour[str(msg.instance_id)] = {
                "grade": str(msg.grade),
                "green_pct": float(msg.green_pct),
                "yellow_pct": float(msg.yellow_pct),
                "glare_pct": float(msg.glare_pct),
            }

    def _on_defect(self, msg: DefectResult) -> None:
        with self._lock:
            self._defect[str(msg.instance_id)] = {
                "category": str(msg.category),
                "rot_pct": float(msg.rot_pct),
                "scar_pct": float(msg.scar_pct),
            }

    def _on_scan(self, msg: Bool) -> None:
        self._set_arm(ARM_IDLE if msg.data else ARM_SORTING)

    def _on_grade(self, msg: GradeResult) -> None:
        instance_id = str(msg.instance_id)
        stamp = msg.header.stamp
        with self._lock:
            curvature = self._curv.get(instance_id)
            colour = self._colour.get(instance_id)
            defects = self._defect.get(instance_id)

        record_id = self._store.next_record_id(self._id_prefix)
        pick = {
            "x": float(msg.pick_xyz.x),
            "y": float(msg.pick_xyz.y),
            "z": float(msg.pick_xyz.z),
            "angle_rad": float(msg.pick_angle_rad),
        }
        images, image_blobs = self._collect_images(instance_id, record_id)
        record = build_record(
            record_id=record_id,
            timestamp=iso_from_stamp(stamp.sec, stamp.nanosec),
            grade=msg.grade,
            confidence=msg.confidence,
            flags=msg.flags,
            curvature=curvature,
            colour=colour,
            defects=defects,
            pick=pick,
            arm_status=ARM_GRADING,
            images=images,
        )
        self._store.add_record(record, image_blobs)

        with self._lock:
            self._latest_grade_id = record_id
            self._arm_status = ARM_GRADING
            # Bound the per-instance caches too.
            for cache in (self._curv, self._colour, self._defect):
                while len(cache) > self._history_max:
                    cache.pop(next(iter(cache)))

        self.get_logger().info(
            f"record {record_id} grade {record['grade']} "
            f"(conf {record['confidence']:.2f}) saved"
        )

    def _tick(self) -> None:
        now = time.monotonic()
        with self._lock:
            stale = self._instance_ids and (now - self._last_detection) > self._detection_stale_s
            if stale:
                self._instance_ids = []

    # Helpers

    def _public_base(self) -> str:
        return f"http://{self._public_host}:{self._http_port}"

    def _live_url(self, seq: int) -> str:
        return f"{self._public_base()}/media/live.jpg?v={seq}"

    def _collect_images(
        self, iid: str, record_id: str
    ) -> tuple[dict[str, str], dict[str, tuple[bytes, str]]]:
        blobs: dict[str, tuple[bytes, str]] = {}

        # Module 1 analysis PNGs written by cucumber_analysis_node.
        inst_dir = self._analysis_dir / iid
        for key, fname in (
            ("roi", "roi.png"),
            ("colorOverlay", "colour_zones.png"),
            ("curvatureOverlay", "curvature.png"),
            ("defects", "defects.png"),
        ):
            path = inst_dir / fname
            if not path.is_file():
                continue
            try:
                mime_type = mimetypes.guess_type(fname)[0] or "image/png"
                blobs[key] = (path.read_bytes(), mime_type)
            except OSError as exc:
                self.get_logger().warn(f"image read failed for {path}: {exc}")

        base = self._public_base()
        images = {
            kind: f"{base}/media/records/{record_id}/{kind}" for kind in blobs
        }
        return images, blobs

    def _set_arm(self, status: str) -> None:
        with self._lock:
            self._arm_status = status

    # FastAPI app

    def _get_live_jpeg(self) -> bytes | None:
        # Concurrent viewers share an encode. Take the snapshot after acquiring
        # the encoder lock so queued requests pick up the newest available frame.
        with self._live_jpeg_lock:
            with self._lock:
                seq = self._live_frame_seq
                frame = self._live_frame
                if frame is None or time.monotonic() - self._live_frame_at > LIVE_FRAME_MAX_AGE_S:
                    return None
            if self._live_jpeg_seq == seq:
                return self._live_jpeg
            height, width = frame.shape[:2]
            if 0 < self._preview_max_width < width:
                size = (
                    self._preview_max_width,
                    max(1, round(height * self._preview_max_width / width)),
                )
                frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self._jpeg_quality],
            )
            if not ok:
                return None
            self._live_jpeg = buf.tobytes()
            self._live_jpeg_seq = seq
            return self._live_jpeg

    def _create_app(self) -> FastAPI:
        app = FastAPI(title="cucumber dashboard bridge")
        app.add_middleware(
            CORSMiddleware,
            allow_origins=self._cors,
            allow_methods=["*"],
            allow_headers=["*"],
        )

        @app.get("/health")
        def health() -> dict:
            with self._lock:
                latest_grade_id = self._latest_grade_id
                arm_status = self._arm_status
                fresh = (
                    self._live_frame is not None
                    and time.monotonic() - self._live_frame_at <= LIVE_FRAME_MAX_AGE_S
                )
                frame = {
                    "url": self._live_url(self._live_frame_seq),
                    "instanceIds": list(self._instance_ids),
                } if fresh else None
            return {
                "ok": True,
                "records": self._store.count(),
                "armStatus": arm_status,
                "latestGradeId": latest_grade_id,
                "frame": frame,
            }

        @app.get("/records")
        def list_records() -> list:
            return self._store.list_records(self._history_max, self._public_base())

        @app.get("/records/{record_id}")
        def get_record(record_id: str):
            rec = self._store.get_record(record_id, self._public_base())
            if rec is None:
                return Response(status_code=404)
            return rec

        @app.delete("/records/{record_id}")
        def delete_record(record_id: str) -> dict:
            if not self._store.delete_record(record_id):
                return Response(status_code=404)
            self.get_logger().info(f"record deleted: {record_id}")
            return {"ok": True, "id": record_id}

        @app.get("/analytics")
        def analytics(days: int = 7) -> dict:
            return compute_analytics(self._store, days)

        @app.get("/settings/thresholds")
        def get_thresholds() -> dict:
            return load_thresholds(self._config_path)

        @app.put("/settings/thresholds")
        async def put_thresholds(payload: dict) -> dict:
            try:
                save_thresholds(self._config_path, payload)
            except Exception as exc:  # noqa: BLE001
                self.get_logger().error(f"threshold save failed: {exc}")
                return Response(status_code=500)
            self.get_logger().info(f"thresholds saved to {self._config_path}")
            return {"ok": True}

        @app.get("/media/live.jpg")
        def live_frame() -> Response:
            jpeg = self._get_live_jpeg()
            if jpeg is None:
                return Response(status_code=503)
            return Response(
                content=jpeg,
                media_type="image/jpeg",
                headers={"Cache-Control": "no-store"},
            )

        @app.get("/media/records/{record_id}/{kind}")
        def record_image(record_id: str, kind: str) -> Response:
            image = self._store.get_image(record_id, kind)
            if image is None:
                return Response(status_code=404)
            data, mime_type = image
            return Response(
                content=data,
                media_type=mime_type,
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )

        return app

    # Lifecycle

    def _start_server(self) -> None:
        config = uvicorn.Config(
            self._app, host=self._bind_host, port=self._http_port,
            ws="none", log_level="warning", access_log=False,
        )
        self._server = uvicorn.Server(config)
        self._thread = threading.Thread(
            target=self._server.run, name="dashboard-http", daemon=True,
        )
        self._thread.start()

    def shutdown(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=2.0)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DashboardBridge()
    executor = MultiThreadedExecutor(num_threads=2)
    executor.add_node(node)
    try:
        executor.spin()
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown()
        executor.shutdown()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
