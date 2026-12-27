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

from .analytics import compute_analytics
from .config import REPO_ROOT, Settings, load_settings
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
    cors_origins: list[str] | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    store = store if store is not None else RecordStore(settings.db_path)
    sync = None if telemetry is not None else RobotSync(settings, store)
    inferencer = CucumberInferencer(settings.fyp_root)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if sync is not None:
            sync.start()
        try:
            yield
        finally:
            if sync is not None:
                sync.stop()

    app = FastAPI(title="cucumber dashboard", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if cors_origins is None else cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def media_base(request: Request) -> str:
        return settings.public_base_url or str(request.base_url).rstrip("/")

    @app.get("/health")
    def health(request: Request, include_records: bool = True) -> dict:
        live = {"robotConnected": False, "armStatus": "IDLE", "frame": None, "latestGradeId": None}
        if telemetry is not None:
            live.update(telemetry.live_state(media_base(request)))
            live["robotConnected"] = True
        elif sync.client.configured:
            try:
                live.update(sync.live_state())
                live["robotConnected"] = True
            except (OSError, ValueError, KeyError):
                pass
        status = {
            **live,
            "ok": True,
            "robot": settings.robot_api_base_url or None,
            "inference": inferencer.available(),
        }
        if include_records:
            status["records"] = store.count()
        return status

    @app.get("/records")
    def list_records(request: Request) -> list:
        return store.list_records(settings.history_max, media_base(request))

    @app.get("/records/{record_id}")
    def get_record(record_id: str, request: Request):
        record = store.get_record(record_id, media_base(request))
        if record is None:
            return Response(status_code=404)
        return record

    @app.get("/analytics")
    def analytics(days: int = 7) -> dict:
        return compute_analytics(store, days)

    @app.delete("/records/{record_id}")
    def delete_record(record_id: str) -> dict:
        if not store.delete_record(record_id):
            raise HTTPException(status_code=404, detail="Record not found.")
        return {"ok": True, "id": record_id}

    @app.get("/settings/thresholds")
    def get_thresholds() -> dict:
        if telemetry is not None:
            return telemetry.get_thresholds()
        if sync.client.configured:
            try:
                return sync.client.get_json("/settings/thresholds")
            except Exception as exc:
                raise HTTPException(
                    status_code=502, detail=f"Robot settings unavailable: {exc}"
                ) from exc
        return DEFAULT_THRESHOLDS

    @app.put("/settings/thresholds")
    def put_thresholds(payload: dict) -> dict:
        if telemetry is not None:
            try:
                telemetry.set_thresholds(payload)
            except Exception as exc:
                logger.exception("Failed to save robot thresholds")
                raise HTTPException(status_code=500, detail="Could not save thresholds.") from exc
            return {"ok": True}
        if sync.client.configured:
            try:
                sync.client.put_json("/settings/thresholds", payload)
            except Exception as exc:
                raise HTTPException(
                    status_code=502, detail=f"Robot settings unavailable: {exc}"
                ) from exc
            return {"ok": True}
        return {
            "ok": False,
            "detail": "Robot is not configured; settings were not persisted.",
        }

    @app.post("/infer")
    async def infer(request: Request, image: UploadFile = File(...)):
        data = await image.read()
        if not data:
            raise HTTPException(status_code=400, detail="The uploaded image is empty.")
        if len(data) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds the {settings.max_upload_mb} MB upload limit.",
            )
        try:
            results = await run_in_threadpool(inferencer.infer, data)
        except NoCucumberDetected as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except InferenceUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except InferenceError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("inference failed")
            raise HTTPException(
                status_code=500, detail=f"Inference failed: {exc}"
            ) from exc

        records: list[dict] = []
        for record, images in results:
            store.upsert_record(record, images)
            local = store.get_record(record["id"], media_base(request))
            if local is not None:
                records.append(local)
        if not records:
            raise HTTPException(
                status_code=500, detail="Inference produced no records."
            )
        return records

    @app.get("/media/live.jpg")
    def live_frame():
        if telemetry is not None:
            data, mime_type = telemetry.live_jpeg(), "image/jpeg"
            if data is None:
                return Response(status_code=503)
        else:
            if not sync.client.configured:
                return Response(status_code=503)
            try:
                data, mime_type = sync.client.get_bytes("/media/live.jpg", timeout=2.0)
            except OSError:
                return Response(status_code=503)
        return Response(
            content=data,
            media_type=mime_type or "image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/media/records/{record_id}/{kind}")
    def record_image(record_id: str, kind: str):
        image = store.get_image(record_id, kind)
        if image is None:
            return Response(status_code=404)
        data, mime_type = image
        return Response(
            content=data,
            media_type=mime_type,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )

    dist = REPO_ROOT / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="ui")
    return app
