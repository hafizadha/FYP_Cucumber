#!/usr/bin/env python3
"""ROS observation -> HTTP API for the cucumber dashboard.

The dashboard polls GET /health, /records, /analytics and /media/live.jpg.
Grading records and inspection images are persisted in SQLite. Settings and
record deletion remain available via their existing REST endpoints.
ROS callbacks never wait for browser requests.
"""
from __future__ import annotations

import math
import os
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import rclpy
import uvicorn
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
    GradeResult,
)

from cucumber_telemetry.records import (
    ARM_GRADING,
    ARM_IDLE,
    ARM_SORTING,
    buildRecord,
    isoFromStamp,
)
from cucumber_telemetry.thresholds import loadThresholds, saveThresholds


DEFAULT_LIVE_FRAME_TOPIC = "/cucumber/vis_frame"
LIVE_FRAME_MAX_AGE_S = 4.0


def _isRawImageTopic(topic: str) -> bool:
    """True for an unmodified camera stream, false for inference overlays."""
    name = topic.rstrip("/").rsplit("/", 1)[-1].lower()
    return name.endswith("image_raw") and "vis" not in name


def _selectLiveFrameTopic(configured: str) -> str:
    """Use the segmentation preview by default and allow raw camera overrides."""
    topic = configured.strip()
    if _isRawImageTopic(topic):
        return topic
    return DEFAULT_LIVE_FRAME_TOPIC


def _findRepoRoot() -> Path | None:
    configured = os.environ.get("FYP_ROOT")
    if configured:
        return Path(configured).expanduser().resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "cucumber-dashboard" / "server" / "app.py").is_file():
            return parent
    return None


def _imgmsgToBgr(message: Image) -> np.ndarray | None:
    try:
        from cv_bridge import CvBridge

        return CvBridge().imgmsg_to_cv2(message, desired_encoding="bgr8")
    except Exception:  # noqa: BLE001  (fall back to a manual decode)
        pass

    imageHeight, imageWidth = int(message.height), int(message.width)
    encoding = (message.encoding or "").lower()
    try:
        if encoding in ("bgr8", "8uc3"):
            return np.frombuffer(message.data, np.uint8).reshape(imageHeight, imageWidth, 3).copy()
        if encoding == "rgb8":
            pixelArray = np.frombuffer(message.data, np.uint8).reshape(imageHeight, imageWidth, 3)
            return pixelArray[:, :, ::-1].copy()
        if encoding == "bgra8":
            pixelArray = np.frombuffer(message.data, np.uint8).reshape(imageHeight, imageWidth, 4)
            return pixelArray[:, :, :3].copy()
    except Exception:  # noqa: BLE001
        return None
    return None


class DashboardBridge(Node):
    def __init__(self) -> None:
        super().__init__("dashboard_bridge")

        # Server
        self.declare_parameter("bind_host", "0.0.0.0")
        self.declare_parameter("http_port", 8000)
        # Empty => use the address the browser connected to.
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
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")

        # Storage
        # Empty => use the existing dashboard database path.
        self.declare_parameter("database_path", "")
        self.declare_parameter("config_path", "")
        self.declare_parameter("record_id_prefix", "cuke")

        self._bindHost = str(self.get_parameter("bind_host").value)
        self._httpPort = int(self.get_parameter("http_port").value)
        self._jpegQuality = int(self.get_parameter("jpeg_quality").value)
        self._previewMaxWidth = int(self.get_parameter("preview_max_width").value)
        self._historyMax = int(self.get_parameter("history_max").value)
        self._framePeriod = (
            1.0 / float(self.get_parameter("frame_throttle_hz").value)
            if float(self.get_parameter("frame_throttle_hz").value) > 0.0
            else 0.0
        )
        self._detectionStaleS = float(self.get_parameter("detection_stale_s").value)
        self._idPrefix = str(self.get_parameter("record_id_prefix").value)
        self._corsOrigins = list(self.get_parameter("cors_origins").value)

        configuredTopic = str(self.get_parameter("live_frame_topic").value)
        self._liveFrameTopic = _selectLiveFrameTopic(configuredTopic)
        if self._liveFrameTopic != configuredTopic.strip():
            self.get_logger().warn(
                f"Unsupported live_frame_topic='{configuredTopic}'; "
                f"using '{self._liveFrameTopic}' instead."
            )

        repositoryRoot = _findRepoRoot()
        if repositoryRoot is None:
            raise RuntimeError("Dashboard source not found. Set FYP_ROOT to the repository root.")
        dashboardDir = repositoryRoot / "cucumber-dashboard"
        sys.path.insert(0, str(dashboardDir))
        from server.app import create_app
        from server.config import loadSettings
        from server.db import RecordStore

        publicHost = str(self.get_parameter("public_host").value).strip()
        publicBase = f"http://{publicHost}:{self._httpPort}" if publicHost else ""
        configPath = str(self.get_parameter("config_path").value).strip()
        self._configPath = (
            Path(configPath).expanduser() if configPath else repositoryRoot / "Module_1" / "config.yaml"
        )
        dbPath = str(self.get_parameter("database_path").value).strip()
        settings = loadSettings()
        settings = replace(
            settings,
            databasePath=Path(dbPath).expanduser() if dbPath else settings.databasePath,
            publicBaseUrl=publicBase,
            robotApiBaseUrl="",
            historyLimit=self._historyMax,
            projectRoot=repositoryRoot,
        )
        self._store = RecordStore(settings.databasePath)

        # State
        self._lock = threading.Lock()
        self._curvatureResults: dict[str, dict] = {}
        self._colourResults: dict[str, dict] = {}
        self._liveFrame: np.ndarray | None = None
        self._liveFrameAt = 0.0
        self._liveFrameSeq = 0
        self._liveJpeg: bytes | None = None
        self._liveJpegSeq = -1
        self._liveJpegLock = threading.Lock()
        self._latestGradeId: str | None = None
        self._armStatus = ARM_IDLE
        self._instanceIds: list[str] = []
        self._lastDetection = 0.0
        self._nextFrameAt = 0.0

        # Subscriptions
        # Keep camera receipt runnable while the default group saves a grade.
        self._cameraCallbacks = MutuallyExclusiveCallbackGroup()
        self.create_subscription(
            Image, self._liveFrameTopic,
            self._onLiveFrame, QoSProfile(
                depth=1, reliability=qos_profile_sensor_data.reliability,
            ),
            callback_group=self._cameraCallbacks,
        )
        self.create_subscription(
            CucumberDetection, str(self.get_parameter("detections_topic").value),
            self._onDetection, 10,
        )
        self.create_subscription(
            CurvatureResult, str(self.get_parameter("curvature_topic").value),
            self._onCurvature, 10,
        )
        self.create_subscription(
            ColourResult, str(self.get_parameter("colour_topic").value),
            self._onColour, 10,
        )
        self.create_subscription(
            GradeResult, str(self.get_parameter("grade_topic").value),
            self._onGrade, 10,
        )
        self.create_subscription(
            Bool, str(self.get_parameter("scan_enable_topic").value),
            self._onScan, 10,
        )

        self.create_timer(1.0, self._tick)

        self._app = create_app(settings, store=self._store, telemetry=self, corsOrigins=self._corsOrigins)
        self._startServer()
        self.get_logger().info(
            f"Dashboard HTTP server listening on {self._bindHost}:{self._httpPort} "
            f"| SQLite {settings.databasePath} | live feed {self._liveFrameTopic}"
        )
        if not (dashboardDir / "dist" / "index.html").is_file():
            self.get_logger().warn(
                "Dashboard web assets missing. Run npm ci && npm run build in cucumber-dashboard, then restart."
            )

    # ROS callbacks

    def _onLiveFrame(self, message: Image) -> None:
        now = time.monotonic()
        # Throttle before allocating/converting the full image.
        # HTTP viewers share the cached JPEG for each frame.
        with self._lock:
            # Allow slight arrival jitter when the input matches the preview rate.
            if now + 0.1 * self._framePeriod < self._nextFrameAt:
                return
        frame = _imgmsgToBgr(message)
        if frame is None:
            return
        with self._lock:
            self._liveFrame = frame
            self._liveFrameAt = now
            self._liveFrameSeq += 1
            self._nextFrameAt = max(self._nextFrameAt, now) + self._framePeriod

    def _onDetection(self, message: CucumberDetection) -> None:
        with self._lock:
            self._instanceIds = [str(message.instance_id)] if message.instance_id else []
            self._lastDetection = time.monotonic()

    def _onCurvature(self, message: CurvatureResult) -> None:
        with self._lock:
            self._curvatureResults[str(message.instance_id)] = {
                "ratio": float(message.ratio),
                "category": str(message.category),
                "spine_length_px": float(message.spine_length_px),
            }

    def _onColour(self, message: ColourResult) -> None:
        with self._lock:
            self._colourResults[str(message.instance_id)] = {
                "grade": str(message.grade),
                "green_pct": float(message.green_pct),
                "yellow_pct": float(message.yellow_pct),
                "glare_pct": float(message.glare_pct),
            }

    def _onScan(self, message: Bool) -> None:
        self._setArm(ARM_IDLE if message.data else ARM_SORTING)

    def _onGrade(self, message: GradeResult) -> None:
        instanceId = str(message.instance_id)
        pick = {
            "x": float(message.pick_xyz.x),
            "y": float(message.pick_xyz.y),
            "z": float(message.pick_xyz.z),
            "angle_rad": float(message.pick_angle_rad),
        }
        coordinates = (pick["x"], pick["y"], pick["z"])
        if (
            "no_grasp" in message.flags
            or "invalid_pick" in message.flags
            or not all(math.isfinite(value) for value in coordinates)
            or all(abs(value) < 1e-6 for value in coordinates)
        ):
            self.get_logger().info(f"Skipping dashboard record for {instanceId}: invalid grasp")
            return

        stamp = message.header.stamp
        with self._lock:
            curvature = self._curvatureResults.get(instanceId)
            colour = self._colourResults.get(instanceId)

        # The old relay imported IDs without advancing the local counter.
        while True:
            recordId = self._store.nextRecordId(self._idPrefix)
            if not (self._store.isDeleted(recordId) or self._store.recordExists(recordId)):
                break
        imageBlobs = {
            kind: (bytes(data), "image/png")
            for kind, data in (
                ("roi", message.roi_png),
                ("colorOverlay", message.color_overlay_png),
                ("curvatureOverlay", message.curvature_overlay_png),
                ("defects", message.defects_png),
            )
            if data
        }
        record = buildRecord(
            recordId=recordId,
            timestamp=isoFromStamp(stamp.sec, stamp.nanosec),
            grade=message.grade,
            confidence=message.confidence,
            flags=message.flags,
            curvature=curvature,
            colour=colour,
            defects={
                "category": message.defects.category,
                "rot_pct": message.defects.rot_pct,
                "scar_pct": message.defects.scar_pct,
            },
            pick=pick,
            armStatus=ARM_GRADING,
            images={},
        )
        self._store.addRecord(record, imageBlobs)

        with self._lock:
            self._latestGradeId = recordId
            self._armStatus = ARM_GRADING
            # Bound the per-instance caches too.
            for cache in (self._curvatureResults, self._colourResults):
                while len(cache) > self._historyMax:
                    cache.pop(next(iter(cache)))

        self.get_logger().info(
            f"record {recordId} grade {record['grade']} "
            f"(conf {record['confidence']:.2f}) saved"
        )

    def _tick(self) -> None:
        now = time.monotonic()
        with self._lock:
            stale = self._instanceIds and (now - self._lastDetection) > self._detectionStaleS
            if stale:
                self._instanceIds = []

    # Helpers

    def _setArm(self, status: str) -> None:
        with self._lock:
            self._armStatus = status

    # FastAPI app

    def live_jpeg(self) -> bytes | None:
        # Concurrent viewers share an encode. Take the snapshot after acquiring
        # the encoder lock so queued requests pick up the newest available frame.
        with self._liveJpegLock:
            with self._lock:
                frameSequence = self._liveFrameSeq
                frame = self._liveFrame
                if frame is None or time.monotonic() - self._liveFrameAt > LIVE_FRAME_MAX_AGE_S:
                    return None
            if self._liveJpegSeq == frameSequence:
                return self._liveJpeg
            height, width = frame.shape[:2]
            if 0 < self._previewMaxWidth < width:
                size = (
                    self._previewMaxWidth,
                    max(1, round(height * self._previewMaxWidth / width)),
                )
                frame = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
            succeeded, encodedJpeg = cv2.imencode(
                ".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), self._jpegQuality],
            )
            if not succeeded:
                return None
            self._liveJpeg = encodedJpeg.tobytes()
            self._liveJpegSeq = frameSequence
            return self._liveJpeg

    def live_state(self, mediaBase: str) -> dict:
        with self._lock:
            fresh = (
                self._liveFrame is not None
                and time.monotonic() - self._liveFrameAt <= LIVE_FRAME_MAX_AGE_S
            )
            frame = {
                "url": f"{mediaBase}/media/live.jpg?v={self._liveFrameSeq}",
                "instanceIds": list(self._instanceIds),
            } if fresh else None
            return {
                "armStatus": self._armStatus,
                "latestGradeId": self._latestGradeId,
                "frame": frame,
            }

    def get_thresholds(self) -> dict:
        return loadThresholds(self._configPath)

    def set_thresholds(self, payload: dict) -> None:
        saveThresholds(self._configPath, payload)

    # Lifecycle

    def _startServer(self) -> None:
        config = uvicorn.Config(
            self._app, host=self._bindHost, port=self._httpPort,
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


def main(arguments=None) -> None:
    rclpy.init(args=arguments)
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
