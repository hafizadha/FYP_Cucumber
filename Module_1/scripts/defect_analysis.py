"""Defect analysis — YOLOv11 segmentation of rot and scars.

Runs the defect segmentation model on the cucumber ROI and scores the detected
rot/scar area as a percentage of the cucumber surface.

Category mapping (segmentation-percentage based, see ``config.yaml`` -> defects):

* ``SEVERE`` — rot >= 3% OR scars > 33%  (Grade C veto)
* ``MINOR``  — rot < 3% (small decay, Grade B ceiling)
* ``MAJOR``  — scars > 10% (Grade B ceiling)
* ``NONE``   — scars <= 10% and no rot (Grade A eligible)

Note: the OBB dimensional (mm/cm^2) scoring described in
``docs/Viva_Defense/05_Defect_Detection.md`` is an alternative FYP 2 upgrade;
the current implementation follows the trained segmentation model.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import supervision as sv
from ultralytics import YOLO

from config import Config, load_config

_DEFAULT_CFG = load_config()

CLASS_ROT = 0
CLASS_SCAR = 1


@lru_cache(maxsize=1)
def get_defect_model(cfg: Config = _DEFAULT_CFG) -> YOLO:
    return YOLO(str(cfg.paths.defect_seg))


def _categorize(rot_pct: float, scar_pct: float, cfg: Config) -> str:
    d = cfg.defects
    if rot_pct >= d.rot_severe_pct or scar_pct > d.scar_severe_pct:
        return "SEVERE"
    if rot_pct > 0.0:
        return "MINOR"
    if scar_pct > d.scar_major_pct:
        return "MAJOR"
    return "NONE"


def analyze_defects(
    roi_bgr: np.ndarray,
    cuke_mask: np.ndarray,
    model: YOLO,
    cfg: Config = _DEFAULT_CFG,
    include_vis: bool = False,
) -> dict:
    """Detect and score defects on a cucumber ROI crop.

    Args:
        roi_bgr: BGR crop of the cucumber (same size as ``cuke_mask``).
        cuke_mask: boolean cucumber mask for the crop.
        model: loaded YOLO defect segmentation model.
        include_vis: when true, also return the annotated inference image
            (``vis``). Scoring logic is unchanged; this only attaches a render.

    Returns:
        dict with keys ``category`` (NONE/MINOR/MAJOR/SEVERE), ``rot_pct`` and
        ``scar_pct`` (percent of cucumber surface area). Adds ``vis`` (BGR
        annotated crop) when ``include_vis`` is true.
    """
    cuke_mask = np.asarray(cuke_mask, dtype=bool)
    cuke_area = int(cuke_mask.sum())

    result = model.predict(
        source=roi_bgr,
        imgsz=cfg.defects.imgsz,
        conf=cfg.defects.conf,
        iou=cfg.defects.iou,
        retina_masks=True,
        verbose=False,
    )[0]
    detections = sv.Detections.from_ultralytics(result)

    rot_area = 0.0
    scar_area = 0.0

    if cuke_area > 0 and len(detections) > 0 and detections.mask is not None:
        for i in range(len(detections)):
            cls = int(detections.class_id[i])
            defect_mask = detections.mask[i].astype(bool) & cuke_mask
            area = float(defect_mask.sum())
            if cls == CLASS_ROT:
                rot_area += area
            elif cls == CLASS_SCAR:
                scar_area += area

    rot_pct = (rot_area / cuke_area * 100.0) if cuke_area else 0.0
    scar_pct = (scar_area / cuke_area * 100.0) if cuke_area else 0.0

    out = {
        "category": _categorize(rot_pct, scar_pct, cfg),
        "rot_pct": round(rot_pct, 3),
        "scar_pct": round(scar_pct, 3),
    }
    if include_vis:
        out["vis"] = np.asarray(result.plot())  # BGR masks + boxes + labels
    return out
