from __future__ import annotations

import logging
from contextlib import asynccontextmanager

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
from .defaults import DEFAULT_THRESHOLDS
from .inference import (
    CucumberInferencer,
    InferenceError,
    InferenceUnavailable,
    NoCucumberDetected,
)
from .robot_sync import RobotSync

logger = logging.getLogger("cucumber-dashboard")


def create_app(
    settings: Settings | None = None,
    *,
    store: RecordStore | None = None,
    telemetry=None,
    corsOrigins: list[str] | None = None,
) -> FastAPI:
    settings = settings or loadSettings()
    store = store if store is not None else RecordStore(settings.databasePath)
    robotSync = None if telemetry is not None else RobotSync(settings, store)
    inferencer = CucumberInferencer(settings.projectRoot)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        if robotSync is not None:
            robotSync.start()
        try:
            yield
        finally:
            if robotSync is not None:
                robotSync.stop()

    application = FastAPI(title="cucumber dashboard", lifespan=lifespan)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if corsOrigins is None else corsOrigins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def mediaBase(request: Request) -> str:
        return settings.publicBaseUrl or str(request.base_url).rstrip("/")

    @application.get("/health")
    def health(request: Request, include_records: bool = True) -> dict:
        liveStatus = {"robotConnected": False, "armStatus": "IDLE", "frame": None, "latestGradeId": None}
        if telemetry is not None:
            liveStatus.update(telemetry.live_state(mediaBase(request)))
            liveStatus["robotConnected"] = True
        elif robotSync.client.configured:
            try:
                liveStatus.update(robotSync.liveState())
                liveStatus["robotConnected"] = True
            except (OSError, ValueError, KeyError):
                pass
        status = {
            **liveStatus,
            "ok": True,
            "robot": settings.robotApiBaseUrl or None,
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
        if telemetry is not None:
            return telemetry.get_thresholds()
        if robotSync.client.configured:
            try:
                return robotSync.client.getJson("/settings/thresholds")
            except Exception as error:
                raise HTTPException(
                    status_code=502, detail=f"Robot settings unavailable: {error}"
                ) from error
        return DEFAULT_THRESHOLDS

    @application.put("/settings/thresholds")
    def put_thresholds(payload: dict) -> dict:
        if telemetry is not None:
            try:
                telemetry.set_thresholds(payload)
            except Exception as error:
                logger.exception("Failed to save robot thresholds")
                raise HTTPException(status_code=500, detail="Could not save thresholds.") from error
            return {"ok": True}
        if robotSync.client.configured:
            try:
                robotSync.client.putJson("/settings/thresholds", payload)
            except Exception as error:
                raise HTTPException(
                    status_code=502, detail=f"Robot settings unavailable: {error}"
                ) from error
            return {"ok": True}
        return {
            "ok": False,
            "detail": "Robot is not configured; settings were not persisted.",
        }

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
        if telemetry is not None:
            imageBytes, mimeType = telemetry.live_jpeg(), "image/jpeg"
            if imageBytes is None:
                return Response(status_code=503)
        else:
            if not robotSync.client.configured:
                return Response(status_code=503)
            try:
                imageBytes, mimeType = robotSync.client.getBytes("/media/live.jpg", timeout=2.0)
            except OSError:
                return Response(status_code=503)
        return Response(
            content=imageBytes,
            media_type=mimeType or "image/jpeg",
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
