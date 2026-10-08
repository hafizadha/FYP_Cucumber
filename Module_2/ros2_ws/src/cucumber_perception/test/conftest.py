"""Ensure the ``cucumber_perception`` package is importable when running tests
directly from the workspace root (without sourcing the install space)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
