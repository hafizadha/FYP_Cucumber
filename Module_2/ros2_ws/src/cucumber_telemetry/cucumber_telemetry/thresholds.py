"""Map the dashboard ``ThresholdSettings`` onto ``Module_1/config.yaml``.

The dashboard Settings tab edits the same thresholds that ``Module_1/config.yaml``
documents as the "single source of truth". ``load_thresholds`` reads that file;
``save_thresholds`` edits the scalar values *in place* (line-by-line) so the
file's comments and layout survive — important because the config is heavily
annotated and shared with Module 1. A full PyYAML round-trip would strip every
comment.

Kept ROS-free so the mapping can be unit-tested without a ROS context.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

# Dashboard defaults (mirror cucumber-dashboard/src/lib/defaults.ts).
DEFAULT_SETTINGS: dict = {
    "inference": {"imgsz": 1024, "conf": 0.8, "iou": 0.7, "retinaMasks": True},
    "curvature": {"straightThreshold": 0.05, "crookedThreshold": 0.2, "smoothWindow": 9},
    "colour": {
        "glareSatMax": 40,
        "glareValMin": 150,
        "yellowHMin": 12,
        "yellowCoreHMax": 20,
        "yellowCoreSMin": 50,
        "yellowBorderHMax": 30,
        "yellowBorderSMin": 100,
        "yellowBMin": 15,
        "edgeErode": 1,
        "gradeAYellowPct": 5.0,
        "gradeBYellowPct": 20.0,
        "glareRejectPct": 40.0,
    },
    "defects": {
        "imgsz": 1024,
        "conf": 0.25,
        "iou": 0.7,
        "rotSeverePct": 3.0,
        "scarMajorPct": 10.0,
        "scarSeverePct": 33.0,
    },
    "grading": {"confidenceFloor": 0.5},
}

# (config section, config key, (settings group, settings key), type)
_MAP: list[tuple[str, str, tuple[str, str], type]] = [
    ("inference", "imgsz", ("inference", "imgsz"), int),
    ("inference", "conf", ("inference", "conf"), float),
    ("inference", "iou", ("inference", "iou"), float),
    ("inference", "retina_masks", ("inference", "retinaMasks"), bool),
    ("curvature", "straight_threshold", ("curvature", "straightThreshold"), float),
    ("curvature", "crooked_threshold", ("curvature", "crookedThreshold"), float),
    ("curvature", "smooth_window", ("curvature", "smoothWindow"), int),
    ("color", "glare_sat_max", ("colour", "glareSatMax"), int),
    ("color", "glare_val_min", ("colour", "glareValMin"), int),
    ("color", "yellow_h_min", ("colour", "yellowHMin"), int),
    ("color", "yellow_core_h_max", ("colour", "yellowCoreHMax"), int),
    ("color", "yellow_core_s_min", ("colour", "yellowCoreSMin"), int),
    ("color", "yellow_border_h_max", ("colour", "yellowBorderHMax"), int),
    ("color", "yellow_border_s_min", ("colour", "yellowBorderSMin"), int),
    ("color", "yellow_b_min", ("colour", "yellowBMin"), int),
    ("color", "edge_erode", ("colour", "edgeErode"), int),
    ("color", "grade_a_yellow_pct", ("colour", "gradeAYellowPct"), float),
    ("color", "grade_b_yellow_pct", ("colour", "gradeBYellowPct"), float),
    ("color", "glare_reject_pct", ("colour", "glareRejectPct"), float),
    ("defects", "imgsz", ("defects", "imgsz"), int),
    ("defects", "conf", ("defects", "conf"), float),
    ("defects", "iou", ("defects", "iou"), float),
    ("defects", "rot_severe_pct", ("defects", "rotSeverePct"), float),
    ("defects", "scar_major_pct", ("defects", "scarMajorPct"), float),
    ("defects", "scar_severe_pct", ("defects", "scarSeverePct"), float),
    ("grading", "confidence_floor", ("grading", "confidenceFloor"), float),
]

_SECTION_RE = re.compile(r"^([A-Za-z_][\w-]*):\s*(?:#.*)?$")
_SCALAR_RE = re.compile(
    r"^(?P<indent> {2})(?P<key>[A-Za-z_][\w-]*):(?P<gap>\s*)"
    r"(?P<value>[^#\n]*?)(?P<trail>\s*#.*)?$"
)


def _setting(settings: dict, group: str, key: str, default):
    try:
        return settings[group][key]
    except (KeyError, TypeError):
        return default


def config_to_settings(cfg: dict) -> dict:
    """Convert a parsed ``config.yaml`` dict to dashboard ``ThresholdSettings``."""
    cfg = cfg or {}
    out = {
        "inference": dict(DEFAULT_SETTINGS["inference"]),
        "curvature": dict(DEFAULT_SETTINGS["curvature"]),
        "colour": dict(DEFAULT_SETTINGS["colour"]),
        "defects": dict(DEFAULT_SETTINGS["defects"]),
        "grading": dict(DEFAULT_SETTINGS["grading"]),
    }
    for section, key, (group, skey), kind in _MAP:
        try:
            raw = cfg[section][key]
        except (KeyError, TypeError):
            continue
        try:
            out[group][skey] = kind(raw)
        except (TypeError, ValueError):
            continue
    return out


def load_thresholds(path: str | Path) -> dict:
    """Read ``Module_1/config.yaml`` and return ``ThresholdSettings``."""
    p = Path(path)
    if not p.is_file():
        return {k: dict(v) for k, v in DEFAULT_SETTINGS.items()}
    with p.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}
    return config_to_settings(cfg)


def _format_value(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    # Floats: compact form without a trailing ".0" (0.8 -> "0.8", 5.0 -> "5").
    return "%g" % float(value)


def _target_values(settings: dict) -> dict[tuple[str, str], str]:
    targets: dict[tuple[str, str], str] = {}
    for section, key, (group, skey), kind in _MAP:
        default = DEFAULT_SETTINGS[group][skey]
        raw = _setting(settings, group, skey, default)
        try:
            coerced = kind(raw)
        except (TypeError, ValueError):
            coerced = kind(default)
        targets[(section, key)] = _format_value(coerced)
    return targets


def render_config(text: str, settings: dict) -> str:
    """Return ``text`` with mapped scalar values replaced, comments intact."""
    targets = _target_values(settings)
    section: str | None = None
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    for line in lines:
        sec_match = _SECTION_RE.match(line.rstrip("\n"))
        if sec_match:
            section = sec_match.group(1)
            out.append(line)
            continue
        scalar = _SCALAR_RE.match(line.rstrip("\n"))
        if scalar and section is not None and (section, scalar.group("key")) in targets:
            new_value = targets[(section, scalar.group("key"))]
            trail = scalar.group("trail") or ""
            newline = "\n" if line.endswith("\n") else ""
            out.append(
                f"{scalar.group('indent')}{scalar.group('key')}:"
                f"{scalar.group('gap')}{new_value}{trail}{newline}"
            )
            continue
        out.append(line)
    return "".join(out)


def save_thresholds(
    path: str | Path, settings: dict, *, backup: bool = True
) -> None:
    """Persist ``settings`` into ``config.yaml`` preserving comments."""
    p = Path(path)
    original = p.read_text(encoding="utf-8") if p.is_file() else ""
    if backup and original:
        backup_path = p.with_suffix(p.suffix + ".bak")
        backup_path.write_text(original, encoding="utf-8")
    p.write_text(render_config(original, settings), encoding="utf-8")
