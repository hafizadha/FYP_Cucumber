"""Ensure the ``cucumber_telemetry`` package is importable when running tests
directly from the package directory (without sourcing the install space)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
