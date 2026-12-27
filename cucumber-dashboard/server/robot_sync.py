from __future__ import annotations

import json
import mimetypes
import threading
import urllib.parse
import urllib.request
from typing import Any

from .config import Settings
from .db import RecordStore
from .images import is_masked_roi

IMAGE_KINDS = ("roi", "colorOverlay", "curvatureOverlay", "defects")


class RobotClient:
    def __init__(self, base_url: str, timeout_s: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    def url(self, path: str) -> str:
        if path.startswith(("http://", "https://")):
            return path
        return f"{self.base_url}{path}"

    def get_json(self, path: str) -> Any:
        with urllib.request.urlopen(
            self.url(path), timeout=self.timeout_s
        ) as response:
            return json.loads(response.read().decode("utf-8"))

    def put_json(self, path: str, payload: Any) -> Any:
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.url(path),
            data=body,
            method="PUT",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
            data = response.read()
        return json.loads(data.decode("utf-8")) if data else None

    def get_bytes(self, path: str, *, timeout: float | None = None) -> tuple[bytes, str]:
        with urllib.request.urlopen(
            self.url(path), timeout=self.timeout_s if timeout is None else timeout
        ) as response:
            data = response.read()
            mime_type = response.headers.get_content_type()
        if not mime_type or mime_type == "application/octet-stream":
            guessed = mimetypes.guess_type(urllib.parse.urlparse(path).path)[0]
            mime_type = guessed or mime_type or "application/octet-stream"
        return data, mime_type


class RobotSync:
    def __init__(
        self,
        settings: Settings,
        store: RecordStore,
    ) -> None:
        self.settings = settings
        self.store = store
        self.client = RobotClient(
            settings.robot_api_base_url, settings.request_timeout_s
        )
        self._stop = threading.Event()
        self._refresh = threading.Event()
        self._last_grade_id: str | None = None
        self._poll_thread: threading.Thread | None = None

    def start(self) -> None:
        if not self.client.configured:
            return
        self._stop.clear()
        self._poll_thread = threading.Thread(
            target=self._poll_loop, name="robot-poll", daemon=True
        )
        self._poll_thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._refresh.set()
        if self._poll_thread is not None:
            self._poll_thread.join()

    def live_state(self) -> dict:
        state = self.client.get_json("/health?include_records=false")
        grade_id = state.get("latestGradeId")
        if grade_id != self._last_grade_id:
            self._last_grade_id = grade_id
            self._refresh.set()
        frame = state.get("frame")
        if frame:
            query = urllib.parse.urlsplit(frame["url"]).query
            frame = {**frame, "url": f"{self.settings.public_base_url}/media/live.jpg?{query}"}
        return {"armStatus": state["armStatus"], "frame": frame,
                "latestGradeId": grade_id}

    def _poll_loop(self) -> None:
        while not self._stop.is_set():
            self._refresh.clear()
            try:
                records = self.client.get_json("/records")
                if isinstance(records, list):
                    for record in reversed(records):
                        if self._stop.is_set():
                            return
                        if isinstance(record, dict):
                            self._ingest(record)
            except Exception:
                pass
            self._refresh.wait(self.settings.sync_interval_s)

    def _ingest(self, record: dict) -> None:
        record_id = str(record.get("id") or "").strip()
        if not record_id:
            return

        if self.store.is_deleted(record_id):
            return
        existing_kinds = self.store.image_kinds(record_id)
        wanted = record.get("images")
        if not isinstance(wanted, dict):
            wanted = {}

        images: dict[str, tuple[bytes, str]] = {}
        for kind in wanted:
            if self._stop.is_set():
                return
            kind = str(kind)
            if kind not in IMAGE_KINDS:
                continue
            if kind in existing_kinds:
                continue
            try:
                data, mime_type = self.client.get_bytes(
                    f"/media/records/{record_id}/{kind}"
                )
            except Exception:
                continue
            if data:
                images[kind] = (data, mime_type)

        roi_image = images.get("roi")
        if roi_image is not None and not is_masked_roi(roi_image[0]):
            images = {}
        if "roi" not in existing_kinds and "roi" not in images:
            return

        self.store.upsert_record(record, images)
