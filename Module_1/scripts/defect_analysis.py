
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

    defect_settings = cfg.defects
    if rot_pct > defect_settings.rot_grade_a_pct or scar_pct > defect_settings.scar_grade_b_pct: 
        return "C"
    if scar_pct <= defect_settings.scar_grade_a_pct:
        return "A"
    return "B"


def analyze_defects(roi_bgr: np.ndarray,cuke_mask: np.ndarray,model: YOLO,cfg: Config = _DEFAULT_CFG,include_vis: bool = False,
) -> dict:

    cuke_mask = np.asarray(cuke_mask, dtype=bool)
    cucumber_area = int(cuke_mask.sum())

    result = model.predict(
        source=roi_bgr,
        imgsz=cfg.defects.imgsz,
        conf=cfg.defects.conf,
        iou=cfg.defects.iou,
        retina_masks=True,
        verbose=False,
    )[0]
    detections = sv.Detections.from_ultralytics(result)

    # Union masks for each class so if overlap, detection only count twice
    rot_mask = np.zeros_like(cuke_mask)
    scar_mask = np.zeros_like(cuke_mask)

    if cucumber_area > 0 and len(detections) > 0 and detections.mask is not None:
        for i in range(len(detections)):
            class_id = int(detections.class_id[i])
            defect_mask = detections.mask[i].astype(bool) & cuke_mask
            if class_id == CLASS_ROT:
                rot_mask |= defect_mask
            elif class_id == CLASS_SCAR:
                scar_mask |= defect_mask

    # If rot and scar overlap, rot takes oveer
    scar_mask &= ~rot_mask

    rot_pct = (float(rot_mask.sum()) / cucumber_area * 100.0) if cucumber_area else 0.0
    scar_pct = (float(scar_mask.sum()) / cucumber_area * 100.0) if cucumber_area else 0.0

    out = {
        "category": _categorize(rot_pct, scar_pct, cfg),
        "rot_pct": round(rot_pct, 3),
        "scar_pct": round(scar_pct, 3),
    }
    if include_vis and (rot_mask.any() or scar_mask.any()):
        out["vis"] = np.asarray(result.plot())  # BGR masks + boxes + labels
    return out
