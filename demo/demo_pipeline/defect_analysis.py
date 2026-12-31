from __future__ import annotations

from functools import lru_cache

import numpy as np
import supervision as sv
from ultralytics import YOLO

from .config import Config, load_config

_DEFAULT_CFG = load_config()

CLASS_ROT = 0
CLASS_SCAR = 1


@lru_cache(maxsize=1)
def get_defect_model(cfg: Config = _DEFAULT_CFG) -> YOLO:
    return YOLO(str(cfg.paths.defect_seg))


def _categorize(rot_pct: float, scar_pct: float, cfg: Config) -> str:
    defect_settings = cfg.defects
    if rot_pct >= defect_settings.rot_severe_pct or scar_pct > defect_settings.scar_severe_pct:
        return "SEVERE"
    if rot_pct > 0.0:
        return "MINOR"
    if scar_pct > defect_settings.scar_major_pct:
        return "MAJOR"
    return "NONE"


def analyze_defects(
    roi_bgr: np.ndarray,
    cuke_mask: np.ndarray,
    model: YOLO,
    cfg: Config = _DEFAULT_CFG,
    include_vis: bool = False,
) -> dict:
    """Detect and score defects on the skin inside the cleaned cucumber mask.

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
    cucumber_area = int(cuke_mask.sum())

    # Keep skin colour and texture, but exclude surrounding objects before YOLO.
    isolated = roi_bgr.copy()
    isolated[~cuke_mask] = 0
    result = model.predict(
        source=isolated,
        imgsz=cfg.defects.imgsz,
        conf=cfg.defects.conf,
        iou=cfg.defects.iou,
        retina_masks=True,
        verbose=False,
    )[0]
    detections = sv.Detections.from_ultralytics(result)

    rot_pixel_count = 0.0
    scar_pixel_count = 0.0

    if cucumber_area > 0 and len(detections) > 0 and detections.mask is not None:
        for i in range(len(detections)):
            class_id = int(detections.class_id[i])
            defect_mask = np.logical_and(detections.mask[i], cuke_mask)
            area = float(defect_mask.sum())
            if class_id == CLASS_ROT:
                rot_pixel_count += area
            elif class_id == CLASS_SCAR:
                scar_pixel_count += area

    rot_pct = (rot_pixel_count / cucumber_area * 100.0) if cucumber_area else 0.0
    scar_pct = (scar_pixel_count / cucumber_area * 100.0) if cucumber_area else 0.0

    out = {
        "category": _categorize(rot_pct, scar_pct, cfg),
        "rot_pct": round(rot_pct, 3),
        "scar_pct": round(scar_pct, 3),
    }
    if include_vis:
        overlay = np.array(result.plot(), copy=True)
        overlay[~cuke_mask] = 0
        out["vis"] = overlay
    return out
