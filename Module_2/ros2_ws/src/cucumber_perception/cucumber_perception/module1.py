"""Find the shared Module 1 scripts so ROS nodes can import them."""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def module1_scripts_dir() -> Path | None:
    """Return the ``Module_1/scripts`` directory, searching upward from here."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "Module_1" / "scripts"
        if (candidate / "config.py").is_file():
            return candidate
    return None


def ensure_module1_on_path() -> Path | None:
    """Add ``Module_1/scripts`` to ``sys.path`` (idempotent)."""
    scripts = module1_scripts_dir()
    if scripts is None:
        return None
    path_str = str(scripts)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)
    return scripts


def repo_root() -> Path | None:
    """Return the repository root (parent of ``Module_1``), searching upward."""
    scripts = module1_scripts_dir()
    if scripts is None:
        return None
    return scripts.parent.parent
