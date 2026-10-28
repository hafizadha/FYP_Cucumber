#!/usr/bin/env python3
"""dashboard_bridge — ROS topics -> REST + WebSocket for the cucumber dashboard.

The laptop dashboard (``/home/hafizadha/FYP/cucumber-dashboard``) is a browser
app: it cannot consume a raw socket, so this node exposes the contract described
in its ``src/api/client.ts``:

    REST  GET  /records              -> list[CucumberRecord] (newest first)
          GET  /records/{id}         -> CucumberRecord | 404
          GET  /settings/thresholds  -> ThresholdSettings
          PUT  /settings/thresholds  -> persist to Module_1/config.yaml
          GET  /media/live.jpg       -> latest annotated camera frame (JPEG)
    WS    /live                      -> {type: connect|disconnect|frame|grade|arm}

The bridge subscribes to the grading topics, buffers each cucumber's sub-results
by ``instance_id``, and on ``GradeResult`` assembles one ``CucumberRecord`` and
pushes it to every connected dashboard. Over the direct Ethernet link the laptop
browser points ``apiBaseUrl`` at ``http://<robot-ip>:8000`` and ``wsUrl`` at
``ws://<robot-ip>:8765/live`` (ports configurable).

Design notes:
* Never blocks the sort pipeline: ROS callbacks only touch in-process state and
  schedule WebSocket sends; uvicorn runs on background threads.
* If the laptop is absent the bridge just buffers/churns; grading is unaffected.
* ``armStatus`` is derived by observation (``/cucumber/scan_enable`` + grade
  timing), so no change to ``sort_controller`` is needed.
"""
from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np
import rclpy
import uvicorn
from fastapi import FastAPI, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from rclpy.executors import MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from cucumber_msgs.msg import (
    ColourResult,
    CucumberDetection,
    CurvatureResult,
    DefectResult,
    GradeResult,
)

from cucumber_telemetry.records import (
    ARM_GRADING,
    ARM_IDLE,
    ARM_SORTING,
    build_record,
    iso_from_stamp,
)
from cucumber_telemetry.thresholds import load_thresholds, save_thresholds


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

        # ── server ────────────────────────────────────────────────────────────
        self.declare_parameter("bind_host", "0.0.0.0")
        self.declare_parameter("http_port", 8000)
        self.declare_parameter("ws_port", 8765)
        # Empty => auto-detect the robot's Ethernet IP for absolute image URLs.
        self.declare_parameter("public_host", "")
        self.declare_parameter("cors_origins", ["*"])
        self.declare_parameter("history_max", 200)
        self.declare_parameter("jpeg_quality", 80)
        self.declare_parameter("frame_throttle_hz", 5.0)
        self.declare_parameter("detection_stale_s", 2.0)

        # ── topics ────────────────────────────────────────────────────────────
        self.declare_parameter("frame_topic", "/cucumber/vis_frame")
        self.declare_parameter("detections_topic", "/cucumber/detections")
        self.declare_parameter("grade_topic", "/cucumber/grade_result")
        self.declare_parameter("curvature_topic", "/cucumber/curvature_result")
        self.declare_parameter("colour_topic", "/cucumber/colour_result")
        self.declare_parameter("defect_topic", "/cucumber/defect_result")
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")

        # ── storage ───────────────────────────────────────────────────────────
        # Empty => resolve under the repository (Module_2/output/...).
        self.declare_parameter("analysis_output_dir", "")
        self.declare_parameter("snapshots_dir", "")
        self.declare_parameter("config_path", "")
        self.declare_parameter("record_id_prefix", "cuke")

        self._bind_host = str(self.get_parameter("bind_host").value)
        self._http_port = int(self.get_parameter("http_port").value)
        self._ws_port = int(self.get_parameter("ws_port").value)
        self._jpeg_quality = int(self.get_parameter("jpeg_quality").value)
        self._history_max = int(self.get_parameter("history_max").value)
        self._frame_period = (
            1.0 / float(self.get_parameter("frame_throttle_hz").value)
            if float(self.get_parameter("frame_throttle_hz").value) > 0.0
            else 0.0
        )
        self._detection_stale_s = float(self.get_parameter("detection_stale_s").value)
        self._id_prefix = str(self.get_parameter("record_id_prefix").value)
        self._cors = list(self.get_parameter("cors_origins").value)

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
        snap_dir = str(self.get_parameter("snapshots_dir").value).strip()
        self._snapshots_dir = (
            Path(snap_dir).expanduser()
            if snap_dir
            else (self._analysis_dir.parent / "dashboard_snapshots" if repo else Path.home() / "cucumber_dashboard_snapshots")
        )
        self._snapshots_dir.mkdir(parents=True, exist_ok=True)

        # ── state ─────────────────────────────────────────────────────────────
        self._lock = threading.Lock()
        self._records: "OrderedDict[str, dict]" = OrderedDict()
        self._curv: dict[str, dict] = {}
        self._colour: dict[str, dict] = {}
        self._defect: dict[str, dict] = {}
        self._latest_frame: np.ndarray | None = None
        self._frame_seq = 0
        self._live_jpeg: bytes | None = None
        self._live_jpeg_seq = -1
        self._arm_status = ARM_IDLE
        self._instance_ids: list[str] = []
        self._last_detection = 0.0
        self._counter = 0
        self._last_frame_broadcast = 0.0
        # NOTE: do not name this ``_clients`` — rclpy.node.Node owns that name
        # for its service clients and the executor would iterate our dicts.
        self._ws_clients: list[dict] = []
        self._servers: list[uvicorn.Server] = []
        self._threads: list[threading.Thread] = []

        # ── subscriptions ─────────────────────────────────────────────────────
        self.create_subscription(
            Image, str(self.get_parameter("frame_topic").value),
            self._on_frame, qos_profile_sensor_data,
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
        self._start_servers()
        self.get_logger().info(
            f"dashboard_bridge up: REST http://{self._bind_host}:{self._http_port} "
            f"| WS ws://{self._bind_host}:{self._ws_port}/live "
            f"| public http://{self._public_host}:{self._http_port}"
        )
        if repo is None:
            self.get_logger().warn(
                "repository root not found; using home-directory output paths."
            )

    # ── ROS callbacks ─────────────────────────────────────────────────────────

    def _on_frame(self, msg: Image) -> None:
        frame = _imgmsg_to_bgr(msg)
        if frame is None:
            return
        now = time.monotonic()
        with self._lock:
            self._latest_frame = frame
            self._frame_seq += 1
            seq = self._frame_seq
            due = (now - self._last_frame_broadcast) >= self._frame_period
            if due:
                self._last_frame_broadcast = now
                ids = list(self._instance_ids)
        if due:
            self._broadcast({"type": "frame", "frame": {"url": self._live_url(seq), "instanceIds": ids}})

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
        iid = str(msg.instance_id)
        stamp = msg.header.stamp
        with self._lock:
            curvature = self._curv.get(iid)
            colour = self._colour.get(iid)
            defects = self._defect.get(iid)
            frame = self._latest_frame
            self._counter += 1
            record_id = f"{self._id_prefix}_{self._counter:04d}"

        pick = {
            "x": float(msg.pick_xyz.x),
            "y": float(msg.pick_xyz.y),
            "z": float(msg.pick_xyz.z),
            "angle_rad": float(msg.pick_angle_rad),
        }
        images = self._build_images(iid, record_id, frame)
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

        with self._lock:
            self._records[record_id] = record
            while len(self._records) > self._history_max:
                self._records.popitem(last=False)
            # Bound the per-instance caches too.
            for cache in (self._curv, self._colour, self._defect):
                while len(cache) > self._history_max:
                    cache.pop(next(iter(cache)))

        self.get_logger().info(
            f"record {record_id} grade {record['grade']} "
            f"(conf {record['confidence']:.2f}) -> dashboard "
            f"({len(self._ws_clients)} client(s))"
        )
        self._set_arm(ARM_GRADING)
        self._broadcast({"type": "grade", "record": record})

    def _tick(self) -> None:
        now = time.monotonic()
        with self._lock:
            stale = self._instance_ids and (now - self._last_detection) > self._detection_stale_s
            if stale:
                self._instance_ids = []

    # ── helpers ───────────────────────────────────────────────────────────────

    def _public_base(self) -> str:
        return f"http://{self._public_host}:{self._http_port}"

    def _live_url(self, seq: int) -> str:
        return f"{self._public_base()}/media/live.jpg?v={seq}"

    def _build_images(self, iid: str, record_id: str, frame: np.ndarray | None) -> dict:
        images: dict[str, str] = {}
        base = self._public_base()

        # Annotated full frame captured at grade time.
        if frame is not None:
            snap = self._snapshots_dir / f"{record_id}_annotated.jpg"
            try:
                cv2.imwrite(
                    str(snap), frame,
                    [int(cv2.IMWRITE_JPEG_QUALITY), self._jpeg_quality],
                )
                images["annotated"] = f"{base}/media/snapshots/{snap.name}"
            except Exception as exc:  # noqa: BLE001
                self.get_logger().warn(f"snapshot write failed: {exc}")

        # Module 1 analysis PNGs written by cucumber_analysis_node.
        inst_dir = self._analysis_dir / iid
        for key, fname in (
            ("roi", "roi.png"),
            ("colorOverlay", "colour_zones.png"),
            ("curvatureOverlay", "curvature.png"),
        ):
            if (inst_dir / fname).is_file():
                images[key] = f"{base}/media/analysis/{iid}/{fname}"
        return images

    def _set_arm(self, status: str) -> None:
        with self._lock:
            changed = status != self._arm_status
            self._arm_status = status
        if changed:
            self._broadcast({"type": "arm", "status": status})

    # ── FastAPI app ───────────────────────────────────────────────────────────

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
                return {
                    "ok": True,
                    "records": len(self._records),
                    "clients": len(self._ws_clients),
                    "armStatus": self._arm_status,
                }

        @app.get("/records")
        def list_records() -> list:
            with self._lock:
                return list(reversed(self._records.values()))

        @app.get("/records/{record_id}")
        def get_record(record_id: str):
            with self._lock:
                rec = self._records.get(record_id)
            if rec is None:
                return Response(status_code=404)
            return rec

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
            with self._lock:
                seq = self._frame_seq
                frame = self._latest_frame
                cached = self._live_jpeg
                cached_seq = self._live_jpeg_seq
            if frame is None:
                return Response(status_code=503)
            if cached is not None and cached_seq == seq:
                jpeg = cached
            else:
                ok, buf = cv2.imencode(
                    ".jpg", frame,
                    [int(cv2.IMWRITE_JPEG_QUALITY), self._jpeg_quality],
                )
                jpeg = buf.tobytes() if ok else None
                with self._lock:
                    self._live_jpeg = jpeg
                    self._live_jpeg_seq = seq
            if jpeg is None:
                return Response(status_code=503)
            return Response(
                content=jpeg,
                media_type="image/jpeg",
                headers={"Cache-Control": "no-store"},
            )

        app.mount(
            "/media/analysis",
            StaticFiles(directory=str(self._analysis_dir), check_dir=False),
            name="analysis",
        )
        app.mount(
            "/media/snapshots",
            StaticFiles(directory=str(self._snapshots_dir), check_dir=False),
            name="snapshots",
        )

        @app.websocket("/live")
        async def live(ws: WebSocket) -> None:
            await ws.accept()
            loop = asyncio.get_running_loop()
            client = {"ws": ws, "loop": loop}
            self._add_client(client)
            try:
                await ws.send_json({"type": "connect"})
                with self._lock:
                    status = self._arm_status
                    latest = next(reversed(self._records.values()), None)
                    seq = self._frame_seq
                    has_frame = self._latest_frame is not None
                await ws.send_json({"type": "arm", "status": status})
                if has_frame:
                    await ws.send_json(
                        {"type": "frame", "frame": {"url": self._live_url(seq), "instanceIds": []}}
                    )
                if latest is not None:
                    await ws.send_json({"type": "grade", "record": latest})
                while True:
                    await ws.receive_text()
            except WebSocketDisconnect:
                pass
            except Exception:  # noqa: BLE001
                pass
            finally:
                self._remove_client(ws)

        return app

    # ── WebSocket fan-out (called from the ROS executor threads) ──────────────

    def _add_client(self, client: dict) -> None:
        with self._lock:
            self._ws_clients.append(client)

    def _remove_client(self, ws: WebSocket) -> None:
        with self._lock:
            self._ws_clients = [c for c in self._ws_clients if c["ws"] is not ws]

    def _broadcast(self, event: dict) -> None:
        with self._lock:
            clients = list(self._ws_clients)
        dead = []
        for c in clients:
            try:
                asyncio.run_coroutine_threadsafe(c["ws"].send_json(event), c["loop"])
            except Exception:  # noqa: BLE001
                dead.append(c)
        if dead:
            with self._lock:
                self._ws_clients = [c for c in self._ws_clients if c not in dead]

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def _start_servers(self) -> None:
        ports = [self._http_port]
        if self._ws_port and self._ws_port != self._http_port:
            ports.append(self._ws_port)
        for port in ports:
            config = uvicorn.Config(
                self._app, host=self._bind_host, port=port,
                log_level="warning", access_log=False,
            )
            server = uvicorn.Server(config)
            thread = threading.Thread(
                target=server.run, name=f"dashboard-uvicorn-{port}", daemon=True
            )
            thread.start()
            self._servers.append(server)
            self._threads.append(thread)

    def shutdown(self) -> None:
        for server in self._servers:
            server.should_exit = True
        for thread in self._threads:
            thread.join(timeout=2.0)


def main(args=None) -> None:
    rclpy.init(args=args)
    node = DashboardBridge()
    executor = MultiThreadedExecutor()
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
