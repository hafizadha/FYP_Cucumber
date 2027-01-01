"""Find the shared Module 1 scripts so ROS nodes can import them."""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def module1ScriptsDir() -> Path | None:
    """Return the ``Module_1/scripts`` directory, searching upward from here."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "Module_1" / "scripts"
        if (candidate / "config.py").is_file():
            return candidate
    return None


def ensureModule1OnPath() -> Path | None:
    """Add ``Module_1/scripts`` to ``sys.path`` (idempotent)."""
    scripts = module1ScriptsDir()
    if scripts is None:
        return None
    pathStr = str(scripts)
    if pathStr not in sys.path:
        sys.path.insert(0, pathStr)
    return scripts
