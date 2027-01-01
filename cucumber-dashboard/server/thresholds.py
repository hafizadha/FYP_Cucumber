"""Read and save dashboard thresholds in Module_1/config.yaml.

Replace scalar values while keeping the file layout and comments."""
from __future__ import annotations

import re
from pathlib import Path

import yaml

# Dashboard defaults (mirror cucumber-dashboard/src/lib/defaults.ts).
DEFAULT_SETTINGS: dict = {
    "inference": {"imgsz": 1024, "conf": 0.8, "iou": 0.7, "retinaMasks": True},
    "curvature": {"crookedThreshold": 0.2},
    "colour": {
        "glareSatMax": 40,
        "glareValMin": 150,
        "yellowHMin": 12,
        "yellowCoreHMax": 40,
        "yellowCoreSMin": 50,
        "yellowBorderHMax": 55,
        "yellowBorderSMin": 100,
        "yellowBMin": 20,
        "edgeErode": 1,
        "gradeAYellowPct": 5.0,
        "gradeBYellowPct": 33.0,
        "glareRejectPct": 40.0,
    },
    "defects": {
        "imgsz": 1024,
        "conf": 0.25,
        "iou": 0.7,
        "rotGradeAPct": 5.0,
        "scarGradeAPct": 5.0,
        "scarGradeBPct": 33.0,
    },
    "grading": {"confidenceFloor": 0.5},
}

# (config section, config key, (settings group, settings key), type)
_SETTING_FIELDS: list[tuple[str, str, tuple[str, str], type]] = [
    ("inference", "imgsz", ("inference", "imgsz"), int),
    ("inference", "conf", ("inference", "conf"), float),
    ("inference", "iou", ("inference", "iou"), float),
    ("inference", "retina_masks", ("inference", "retinaMasks"), bool),
    ("curvature", "crooked_threshold", ("curvature", "crookedThreshold"), float),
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
    ("defects", "rot_grade_a_pct", ("defects", "rotGradeAPct"), float),
    ("defects", "scar_grade_a_pct", ("defects", "scarGradeAPct"), float),
    ("defects", "scar_grade_b_pct", ("defects", "scarGradeBPct"), float),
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


def configToSettings(config: dict) -> dict:
    """Convert a parsed ``config.yaml`` dict to dashboard ``ThresholdSettings``."""
    config = config or {}
    outputLines = {
        "inference": dict(DEFAULT_SETTINGS["inference"]),
        "curvature": dict(DEFAULT_SETTINGS["curvature"]),
        "colour": dict(DEFAULT_SETTINGS["colour"]),
        "defects": dict(DEFAULT_SETTINGS["defects"]),
        "grading": dict(DEFAULT_SETTINGS["grading"]),
    }
    for section, key, (group, settingKey), kind in _SETTING_FIELDS:
        try:
            raw = config[section][key]
        except (KeyError, TypeError):
            continue
        try:
            outputLines[group][settingKey] = kind(raw)
        except (TypeError, ValueError):
            continue
    return outputLines


def loadThresholds(path: str | Path) -> dict:
    """Read ``Module_1/config.yaml`` and return ``ThresholdSettings``."""
    configPath = Path(path)
    if not configPath.is_file():
        return {keyName: dict(sectionValues) for keyName, sectionValues in DEFAULT_SETTINGS.items()}
    with configPath.open("r", encoding="utf-8") as configFile:
        config = yaml.safe_load(configFile) or {}
    return configToSettings(config)


def _formatValue(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    # Floats: compact form without a trailing ".0" (0.8 -> "0.8", 5.0 -> "5").
    return "%g" % float(value)


def _targetValues(settings: dict) -> dict[tuple[str, str], str]:
    targets: dict[tuple[str, str], str] = {}
    for section, key, (group, settingKey), kind in _SETTING_FIELDS:
        default = DEFAULT_SETTINGS[group][settingKey]
        raw = _setting(settings, group, settingKey, default)
        try:
            coerced = kind(raw)
        except (TypeError, ValueError):
            coerced = kind(default)
        targets[(section, key)] = _formatValue(coerced)
    return targets


def renderConfig(text: str, settings: dict) -> str:
    """Return ``text`` with mapped scalar values replaced, comments intact."""
    targets = _targetValues(settings)
    section: str | None = None
    lines = text.splitlines(keepends=True)
    outputLines: list[str] = []
    for line in lines:
        sectionMatch = _SECTION_RE.match(line.rstrip("\n"))
        if sectionMatch:
            section = sectionMatch.group(1)
            outputLines.append(line)
            continue
        scalar = _SCALAR_RE.match(line.rstrip("\n"))
        if scalar and section is not None and (section, scalar.group("key")) in targets:
            newValue = targets[(section, scalar.group("key"))]
            trail = scalar.group("trail") or ""
            newline = "\n" if line.endswith("\n") else ""
            outputLines.append(
                f"{scalar.group('indent')}{scalar.group('key')}:"
                f"{scalar.group('gap')}{newValue}{trail}{newline}"
            )
            continue
        outputLines.append(line)
    return "".join(outputLines)


def saveThresholds(
    path: str | Path, settings: dict, *, backup: bool = True
) -> None:
    """Persist ``settings`` into ``config.yaml`` preserving comments."""
    configPath = Path(path)
    original = configPath.read_text(encoding="utf-8") if configPath.is_file() else ""
    if backup and original:
        backupPath = configPath.with_suffix(configPath.suffix + ".bak")
        backupPath.write_text(original, encoding="utf-8")
    configPath.write_text(renderConfig(original, settings), encoding="utf-8")
