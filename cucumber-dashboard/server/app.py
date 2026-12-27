from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import (
    FastAPI,
    File,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from .analytics import compute_analytics
from .config import REPO_ROOT, load_settings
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

settings = load_settings()
store = RecordStore(settings.db_path)


sync = RobotSync(settings, store)
inferencer = CucumberInferencer(settings.fyp_root)


@asynccontextmanager
async def lifespan(app: FastAPI):
    sync.start()
    try:
        yield
    finally:
        sync.stop()


app = FastAPI(title="cucumber dashboard", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    live = {"robotConnected": False, "armStatus": "IDLE", "frame": None, "latestGradeId": None}
    if sync.client.configured:
        try:
            live.update(sync.live_state())
            live["robotConnected"] = True
        except (OSError, ValueError, KeyError):
            pass
    return {
        **live,
        "ok": True,
        "records": store.count(),
        "robot": settings.robot_api_base_url or None,
        "inference": inferencer.available(),
    }


@app.get("/records")
def list_records() -> list:
    return store.list_records(settings.history_max, settings.public_base_url)


@app.get("/records/{record_id}")
def get_record(record_id: str):
    record = store.get_record(record_id, settings.public_base_url)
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
async def infer(image: UploadFile = File(...)):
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
        local = store.get_record(record["id"], settings.public_base_url)
        if local is not None:
            records.append(local)
    if not records:
        raise HTTPException(
            status_code=500, detail="Inference produced no records."
        )
    return records


@app.get("/media/live.jpg")
def live_frame():
    if not sync.client.configured:
        return Response(status_code=503)
    try:
        data, mime_type = sync.client.get_bytes("/media/live.jpg", timeout=2.0)
    except Exception:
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
