"""Central configuration loader for Module 1.

Loads ``Module_1/config.yaml`` and exposes typed, path-resolved values so every
script shares one source of truth for model paths, inference parameters and
grading thresholds.

Usage::

    from config import load_config

    CFG = load_config()
    model = YOLO(str(CFG.paths.cucumber_seg))
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "Module_1" / "config.yaml"


def _resolve(value: str) -> Path:
    return (REPO_ROOT / value).resolve()


@dataclass(frozen=True)
class Paths:
    cucumber_seg: Path
    defect_seg: Path
    input_images: Path
    output_dir: Path


@dataclass(frozen=True)
class Training:
    project_dir: Path
    cucumber_dataset: Path
    cucumber_run: str
    cucumber_base: str
    defects_dataset: Path
    defects_run: str
    defects_base: str


@dataclass(frozen=True)
class Inference:
    imgsz: int
    conf: float
    iou: float
    retina_masks: bool


@dataclass(frozen=True)
class Curvature:
    straight_threshold: float
    crooked_threshold: float
    smooth_window: int


@dataclass(frozen=True)
class Color:
    glare_sat_max: int
    glare_val_min: int
    yellow_h_min: int
    yellow_core_h_max: int
    yellow_core_s_min: int
    yellow_border_h_max: int
    yellow_border_s_min: int
    yellow_b_min: int
    edge_erode: int
    grade_a_yellow_pct: float
    grade_b_yellow_pct: float
    glare_reject_pct: float


@dataclass(frozen=True)
class Defects:
    imgsz: int
    conf: float
    iou: float
    rot_severe_pct: float
    scar_major_pct: float
    scar_severe_pct: float


@dataclass(frozen=True)
class Grading:
    confidence_floor: float


@dataclass(frozen=True)
class Config:
    paths: Paths
    training: Training
    inference: Inference
    curvature: Curvature
    color: Color
    defects: Defects
    grading: Grading


@lru_cache(maxsize=1)
def load_config(path: Path = CONFIG_PATH) -> Config:
    raw = yaml.safe_load(path.read_text())

    p = raw["paths"]
    paths = Paths(
        cucumber_seg=_resolve(p["weights"]["cucumber_seg"]),
        defect_seg=_resolve(p["weights"]["defect_seg"]),
        input_images=_resolve(p["input_images"]),
        output_dir=_resolve(p["output_dir"]),
    )

    t = raw["training"]
    training = Training(
        project_dir=_resolve(t["project_dir"]),
        cucumber_dataset=_resolve(t["cucumber_dataset"]),
        cucumber_run=t["cucumber_run"],
        cucumber_base=t["cucumber_base"],
        defects_dataset=_resolve(t["defects_dataset"]),
        defects_run=t["defects_run"],
        defects_base=t["defects_base"],
    )

    return Config(
        paths=paths,
        training=training,
        inference=Inference(**raw["inference"]),
        curvature=Curvature(**raw["curvature"]),
        color=Color(**raw["color"]),
        defects=Defects(**raw["defects"]),
        grading=Grading(**raw["grading"]),
    )
