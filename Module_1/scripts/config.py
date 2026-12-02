"""Read Module_1/config.yaml into typed settings.

Resolve paths from the repository root. The loaded settings are cached."""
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
    crooked_threshold: float
    smooth_window: int


@dataclass(frozen=True)
class WhiteBalance:
    enabled: bool
    g_b: float
    g_g: float
    g_r: float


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
    white_balance: WhiteBalance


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

    path_settings = raw["paths"]
    paths = Paths(
        cucumber_seg=_resolve(path_settings["weights"]["cucumber_seg"]),
        defect_seg=_resolve(path_settings["weights"]["defect_seg"]),
        input_images=_resolve(path_settings["input_images"]),
        output_dir=_resolve(path_settings["output_dir"]),
    )

    training_settings = raw["training"]
    training = Training(
        project_dir=_resolve(training_settings["project_dir"]),
        cucumber_dataset=_resolve(training_settings["cucumber_dataset"]),
        cucumber_run=training_settings["cucumber_run"],
        cucumber_base=training_settings["cucumber_base"],
        defects_dataset=_resolve(training_settings["defects_dataset"]),
        defects_run=training_settings["defects_run"],
        defects_base=training_settings["defects_base"],
    )

    color_settings = raw["color"]
    white_balance = color_settings.get("white_balance", {})
    color = Color(
        glare_sat_max=color_settings["glare_sat_max"],
        glare_val_min=color_settings["glare_val_min"],
        yellow_h_min=color_settings["yellow_h_min"],
        yellow_core_h_max=color_settings["yellow_core_h_max"],
        yellow_core_s_min=color_settings["yellow_core_s_min"],
        yellow_border_h_max=color_settings["yellow_border_h_max"],
        yellow_border_s_min=color_settings["yellow_border_s_min"],
        yellow_b_min=color_settings["yellow_b_min"],
        edge_erode=color_settings["edge_erode"],
        grade_a_yellow_pct=color_settings["grade_a_yellow_pct"],
        grade_b_yellow_pct=color_settings["grade_b_yellow_pct"],
        glare_reject_pct=color_settings["glare_reject_pct"],
        white_balance=WhiteBalance(
            enabled=white_balance.get("enabled", False),
            g_b=white_balance.get("g_b", 1.0),
            g_g=white_balance.get("g_g", 1.0),
            g_r=white_balance.get("g_r", 1.0),
        ),
    )

    return Config(
        paths=paths,
        training=training,
        inference=Inference(**raw["inference"]),
        curvature=Curvature(**raw["curvature"]),
        color=color,
        defects=Defects(**raw["defects"]),
        grading=Grading(**raw["grading"]),
    )
