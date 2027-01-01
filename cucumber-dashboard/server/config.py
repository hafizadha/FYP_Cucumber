from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = REPO_ROOT.parent


def _resolveConfiguredPath(value: str | None, default: Path) -> Path:
    return Path(value).expanduser() if value else default


def _readIntSetting(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def _readFloatSetting(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    databasePath: Path
    publicBaseUrl: str
    robotApiBaseUrl: str
    syncIntervalSeconds: float
    requestTimeoutSeconds: float
    historyLimit: int
    projectRoot: Path
    maxUploadMegabytes: int


def loadSettings() -> Settings:
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    port = _readIntSetting("DASHBOARD_PORT", 8000)
    publicBaseUrl = os.environ.get(
        "DASHBOARD_PUBLIC_BASE_URL", f"http://localhost:{port}"
    ).rstrip("/")
    robotApiBaseUrl = os.environ.get("ROBOT_API_BASE_URL", "").strip().rstrip("/")
    projectRoot = _resolveConfiguredPath(
        os.environ.get("FYP_ROOT"), PROJECT_ROOT
    ).resolve()
    databasePath = _resolveConfiguredPath(
        os.environ.get("CUCUMBER_DB_PATH"), REPO_ROOT / "server" / "data" / "cucumber.db"
    ).resolve()
    return Settings(
        host=host,
        port=port,
        databasePath=databasePath,
        publicBaseUrl=publicBaseUrl,
        robotApiBaseUrl=robotApiBaseUrl,
        syncIntervalSeconds=max(0.5, _readFloatSetting("ROBOT_SYNC_INTERVAL_S", 5.0)),
        requestTimeoutSeconds=max(1.0, _readFloatSetting("ROBOT_REQUEST_TIMEOUT_S", 8.0)),
        historyLimit=max(1, _readIntSetting("DASHBOARD_HISTORY_MAX", 500)),
        projectRoot=projectRoot,
        maxUploadMegabytes=max(1, _readIntSetting("MAX_UPLOAD_MB", 25)),
    )
