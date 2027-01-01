from __future__ import annotations

import json
import mimetypes
import threading
import urllib.parse
import urllib.request
from typing import Any

from .config import Settings
from .db import RecordStore
from .images import isMaskedRoi

IMAGE_KINDS = ("roi", "colorOverlay", "curvatureOverlay", "defects")


class RobotClient:
    def __init__(self, baseUrl: str, timeoutSeconds: float) -> None:
        self.baseUrl = baseUrl.rstrip("/")
        self.timeoutSeconds = timeoutSeconds

    @property
    def configured(self) -> bool:
        return bool(self.baseUrl)

    def url(self, path: str) -> str:
        if path.startswith(("http://", "https://")):
            return path
        return f"{self.baseUrl}{path}"

    def getJson(self, path: str) -> Any:
        with urllib.request.urlopen(
            self.url(path), timeout=self.timeoutSeconds
        ) as response:
            return json.loads(response.read().decode("utf-8"))

    def putJson(self, path: str, payload: Any) -> Any:
        requestBody = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.url(path),
            data=requestBody,
            method="PUT",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeoutSeconds) as response:
            responseBody = response.read()
        return json.loads(responseBody.decode("utf-8")) if responseBody else None

    def getBytes(self, path: str, *, timeout: float | None = None) -> tuple[bytes, str]:
        with urllib.request.urlopen(
            self.url(path), timeout=self.timeoutSeconds if timeout is None else timeout
        ) as response:
            imageBytes = response.read()
            mimeType = response.headers.get_content_type()
        if not mimeType or mimeType == "application/octet-stream":
            guessed = mimetypes.guess_type(urllib.parse.urlparse(path).path)[0]
            mimeType = guessed or mimeType or "application/octet-stream"
        return imageBytes, mimeType


class RobotSync:
    def __init__(
        self,
        settings: Settings,
        store: RecordStore,
    ) -> None:
        self.settings = settings
        self.store = store
        self.client = RobotClient(
            settings.robotApiBaseUrl, settings.requestTimeoutSeconds
        )
        self._stop = threading.Event()
        self._refresh = threading.Event()
        self._lastGradeId: str | None = None
        self._pollThread: threading.Thread | None = None

    def start(self) -> None:
        if not self.client.configured:
            return
        self._stop.clear()
        self._pollThread = threading.Thread(
            target=self._pollLoop, name="robot-poll", daemon=True
        )
        self._pollThread.start()

    def stop(self) -> None:
        self._stop.set()
        self._refresh.set()
        if self._pollThread is not None:
            self._pollThread.join()

    def liveState(self) -> dict:
        state = self.client.getJson("/health?include_records=false")
        gradeId = state.get("latestGradeId")
        if gradeId != self._lastGradeId:
            self._lastGradeId = gradeId
            self._refresh.set()
        frame = state.get("frame")
        if frame:
            query = urllib.parse.urlsplit(frame["url"]).query
            frame = {**frame, "url": f"{self.settings.publicBaseUrl}/media/live.jpg?{query}"}
        return {"armStatus": state["armStatus"], "frame": frame,
                "latestGradeId": gradeId}

    def _pollLoop(self) -> None:
        while not self._stop.is_set():
            self._refresh.clear()
            try:
                records = self.client.getJson("/records")
                if isinstance(records, list):
                    for record in reversed(records):
                        if self._stop.is_set():
                            return
                        if isinstance(record, dict):
                            self._ingest(record)
            except Exception:
                pass
            self._refresh.wait(self.settings.syncIntervalSeconds)

    def _ingest(self, record: dict) -> None:
        recordId = str(record.get("id") or "").strip()
        if not recordId:
            return

        if self.store.isDeleted(recordId):
            return
        existingKinds = self.store.imageKinds(recordId)
        wanted = record.get("images")
        if not isinstance(wanted, dict):
            wanted = {}

        images: dict[str, tuple[bytes, str]] = {}
        for imageKind in wanted:
            if self._stop.is_set():
                return
            imageKind = str(imageKind)
            if imageKind not in IMAGE_KINDS:
                continue
            if imageKind in existingKinds:
                continue
            try:
                imageBytes, mimeType = self.client.getBytes(
                    f"/media/records/{recordId}/{imageKind}"
                )
            except Exception:
                continue
            if imageBytes:
                images[imageKind] = (imageBytes, mimeType)

        roiImage = images.get("roi")
        if roiImage is not None and not isMaskedRoi(roiImage[0]):
            images = {}
        if "roi" not in existingKinds and "roi" not in images:
            return

        self.store.upsertRecord(record, images)
