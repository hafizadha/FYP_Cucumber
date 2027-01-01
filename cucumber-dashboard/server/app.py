from __future__ import annotations

import base64
import binascii
import logging
import re
import threading
import time
from typing import Literal

from pydantic import BaseModel

from fastapi import (
    FastAPI,
    File,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .analytics import computeAnalytics
from .config import REPO_ROOT, Settings, loadSettings
from .db import RecordStore
from .inference import (
    CucumberInferencer,
    InferenceError,
    InferenceUnavailable,
    NoCucumberDetected,
)
from .thresholds import loadThresholds, saveThresholds

logger = logging.getLogger("cucumber-dashboard")


class LiveTelemetry(BaseModel):
    armStatus: Literal["IDLE", "GRADING", "SORTING", "ERROR"]
    instanceIds: list[str]
    jpeg: str | None = None


class RecordTelemetry(BaseModel):
    record: dict
    images: dict[str, str]


def _decodeImage(encoded: str) -> bytes:
    if len(encoded) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Telemetry image is too large.")
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error) as error:
        raise HTTPException(status_code=422, detail="Malformed telemetry image.") from error


def create_app(
    settings: Settings | None = None,
    *,
    store: RecordStore | None = None,
    corsOrigins: list[str] | None = None,
) -> FastAPI:
    settings = settings or loadSettings()
    store = store if store is not None else RecordStore(settings.databasePath)
    inferencer = CucumberInferencer(settings.projectRoot)
    thresholdPath = settings.projectRoot / "Module_1" / "config.yaml"
    lock = threading.Lock()
    lastHeartbeat = float("-inf")
    lastGradeId = None
    armStatus = "IDLE"
    instanceIds: list[str] = []
    previewJpeg: bytes | None = None
    previewVersion = 0

    application = FastAPI(title="cucumber dashboard")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if corsOrigins is None else corsOrigins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def mediaBase(request: Request) -> str:
        return settings.publicBaseUrl or str(request.base_url).rstrip("/")

    @application.post("/telemetry/live", status_code=204)
    def receiveLive(payload: LiveTelemetry) -> Response:
        nonlocal lastHeartbeat, armStatus, instanceIds, previewJpeg, previewVersion
        jpeg = _decodeImage(payload.jpeg) if payload.jpeg else None
        if jpeg is not None and not jpeg.startswith(b"\xff\xd8"):
            raise HTTPException(status_code=422, detail="Expected a JPEG preview.")
        with lock:
            lastHeartbeat = time.monotonic()
            armStatus = payload.armStatus
            instanceIds = payload.instanceIds
            if previewJpeg != jpeg:
                previewVersion += 1
                previewJpeg = jpeg
        return Response(status_code=204)

    @application.post("/telemetry/records", status_code=204)
    def receiveRecord(payload: RecordTelemetry) -> Response:
        nonlocal lastGradeId
        recordId = payload.record.get("id")
        if not isinstance(recordId, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", recordId):
            raise HTTPException(status_code=422, detail="Invalid telemetry record ID.")
        if not set(payload.images) <= {"roi", "colorOverlay", "curvatureOverlay", "defects"}:
            raise HTTPException(status_code=422, detail="Invalid telemetry image type.")
        images = {}
        for kind, encoded in payload.images.items():
            imageBytes = _decodeImage(encoded)
            if not imageBytes.startswith(b"\x89PNG\r\n\x1a\n"):
                raise HTTPException(status_code=422, detail="Expected a PNG inspection image.")
            images[kind] = (imageBytes, "image/png")
        with lock:
            if not store.isDeleted(recordId):
                try:
                    if not store.recordExists(recordId):
                        store.addRecord(payload.record, images)
                except (AttributeError, KeyError, TypeError, ValueError) as error:
                    raise HTTPException(status_code=422, detail="Invalid grading record.") from error
                lastGradeId = recordId
        return Response(status_code=204)

    @application.get("/health")
    def health(request: Request, include_records: bool = True) -> dict:
        with lock:
            connected = time.monotonic() - lastHeartbeat <= 4.0
            frame = {
                "url": f"{mediaBase(request)}/media/live.jpg?v={previewVersion}",
                "instanceIds": instanceIds,
            } if connected and previewJpeg is not None else None
            status = {
                "robotConnected": connected,
                "armStatus": armStatus if connected else "IDLE",
                "frame": frame,
                "latestGradeId": lastGradeId,
                "ok": True,
                "robot": None,
                "inference": inferencer.available(),
            }
        if include_records:
            status["records"] = store.count()
        return status

    @application.get("/records")
    def list_records(request: Request) -> list:
        return store.listRecords(settings.historyLimit, mediaBase(request))

    @application.get("/records/{record_id}")
    def get_record(record_id: str, request: Request):
        record = store.getRecord(record_id, mediaBase(request))
        if record is None:
            return Response(status_code=404)
        return record

    @application.get("/analytics")
    def analytics(days: int = 7) -> dict:
        return computeAnalytics(store, days)

    @application.delete("/records/{record_id}")
    def delete_record(record_id: str) -> dict:
        if not store.deleteRecord(record_id):
            raise HTTPException(status_code=404, detail="Record not found.")
        return {"ok": True, "id": record_id}

    @application.get("/settings/thresholds")
    def get_thresholds() -> dict:
        with lock:
            return loadThresholds(thresholdPath)

    @application.put("/settings/thresholds")
    def put_thresholds(payload: dict) -> dict:
        if not thresholdPath.is_file():
            return {"ok": False, "detail": "Module 1 configuration is unavailable."}
        try:
            with lock:
                saveThresholds(thresholdPath, payload)
        except Exception as error:
            logger.exception("Failed to save robot thresholds")
            raise HTTPException(status_code=500, detail="Could not save thresholds.") from error
        return {"ok": True}

    @application.post("/infer")
    async def infer(request: Request, image: UploadFile = File(...)):
        imageBytes = await image.read()
        if not imageBytes:
            raise HTTPException(status_code=400, detail="The uploaded image is empty.")
        if len(imageBytes) > settings.maxUploadMegabytes * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds the {settings.maxUploadMegabytes} MB upload limit.",
            )
        try:
            results = await run_in_threadpool(inferencer.infer, imageBytes)
        except NoCucumberDetected as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        except InferenceUnavailable as error:
            raise HTTPException(status_code=503, detail=str(error)) from error
        except InferenceError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        except Exception as error:
            logger.exception("inference failed")
            raise HTTPException(
                status_code=500, detail=f"Inference failed: {error}"
            ) from error

        records: list[dict] = []
        for record, images in results:
            store.upsertRecord(record, images)
            savedRecord = store.getRecord(record["id"], mediaBase(request))
            if savedRecord is not None:
                records.append(savedRecord)
        if not records:
            raise HTTPException(
                status_code=500, detail="Inference produced no records."
            )
        return records

    @application.get("/media/live.jpg")
    def live_frame():
        with lock:
            imageBytes = previewJpeg if time.monotonic() - lastHeartbeat <= 4.0 else None
        if imageBytes is None:
            return Response(status_code=503)
        return Response(
            content=imageBytes,
            media_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    @application.get("/media/records/{record_id}/{kind}")
    def record_image(record_id: str, kind: str):
        image = store.getImage(record_id, kind)
        if image is None:
            return Response(status_code=404)
        imageBytes, mimeType = image
        return Response(
            content=imageBytes,
            media_type=mimeType,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    frontendDirectory = REPO_ROOT / "dist"
    if frontendDirectory.is_dir():
        application.mount("/", StaticFiles(directory=str(frontendDirectory), html=True), name="ui")
    return application
