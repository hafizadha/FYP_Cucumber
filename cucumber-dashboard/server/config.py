from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT.parent


def _path(value: str | None, default: Path) -> Path:
    return Path(value).expanduser() if value else default


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    db_path: Path
    public_base_url: str
    robot_api_base_url: str
    sync_interval_s: float
    request_timeout_s: float
    history_max: int
    fyp_root: Path
    max_upload_mb: int


def load_settings() -> Settings:
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = _int("DASHBOARD_PORT", 8000)
    public_base_url = os.environ.get(
        "DASHBOARD_PUBLIC_BASE_URL", f"http://localhost:{port}"
    ).rstrip("/")
    robot_api_base_url = os.environ.get("ROBOT_API_BASE_URL", "").strip().rstrip("/")
    fyp_root = _path(
        os.environ.get("FYP_ROOT"), PROJECT_ROOT
    ).resolve()
    db_path = _path(
        os.environ.get("CUCUMBER_DB_PATH"), REPO_ROOT / "server" / "data" / "cucumber.db"
    ).resolve()
    return Settings(
        host=host,
        port=port,
        db_path=db_path,
        public_base_url=public_base_url,
        robot_api_base_url=robot_api_base_url,
        sync_interval_s=max(0.5, _float("ROBOT_SYNC_INTERVAL_S", 5.0)),
        request_timeout_s=max(1.0, _float("ROBOT_REQUEST_TIMEOUT_S", 8.0)),
        history_max=max(1, _int("DASHBOARD_HISTORY_MAX", 500)),
        fyp_root=fyp_root,
        max_upload_mb=max(1, _int("MAX_UPLOAD_MB", 25)),
    )
