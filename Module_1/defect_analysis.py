"""
Defect analysis: segment rots and scars on the cucumber surface.

Taxonomy (per project decision):
    - rots   — combined "rot" + "disease" lesions (severe defects)
    - scars  — surface scarring (cosmetic defects, less severe)

The YOLOv11-seg defects model has not been trained yet, so this module ships
as a STUB. `analyze_defects(crop_bgra, model=None)` returns a zero-defect
record with `model_loaded=False`. The rest of the pipeline (grading, summary,
diagnostics) is identical whether the stub or a real model is active —
swapping the model in later is a one-line change in inference.py.

All thresholds below are THEORETICAL placeholders and must be re-tuned once
the model is trained and a labelled validation set exists.
"""

import numpy as np
ROTS_WEIGHT = 2.0
SCARS_WEIGHT = 1.0

# Weighted-percentage cut-points for the categorical defect grade.
DEFECT_MINOR_THRESHOLD = 1.0
DEFECT_MAJOR_THRESHOLD = 5.0
DEFECT_SEVERE_THRESHOLD = 15.0


def classify_defects(rots_pct: float, scars_pct: float) -> str:
    """Map raw area percentages to one of NONE / MINOR / MAJOR / SEVERE."""
    weighted = ROTS_WEIGHT * rots_pct + SCARS_WEIGHT * scars_pct
    if weighted < DEFECT_MINOR_THRESHOLD:
        return "NONE"
    if weighted < DEFECT_MAJOR_THRESHOLD:
        return "MINOR"
    if weighted < DEFECT_SEVERE_THRESHOLD:
        return "MAJOR"
    return "SEVERE"


def analyze_defects(crop_bgra: np.ndarray, model=None) -> dict:
    """
    Segment defects on a BGRA cucumber crop and return per-class area %.

    Parameters
    ----------
    crop_bgra : ndarray (H, W, 4)
        BGRA crop where the alpha channel encodes the cucumber mask.
    model : ultralytics.YOLO | None
        Trained defects-seg model. When None (current default), this function
        returns a zero-defect placeholder so the pipeline still runs end-to-end.

    Returns
    -------
    dict with keys:
        rots_pct, scars_pct  — defect area as % of cucumber surface
        category             — NONE | MINOR | MAJOR | SEVERE
        model_loaded         — bool, False when stubbed
    """
    if model is None:
        return {
            "rots_pct": 0.0,
            "scars_pct": 0.0,
            "category": "NONE",
            "model_loaded": False,
        }


    # --- Future implementation (once the defects model is trained) ---
    # 1. Run model.predict on crop_bgra[:, :, :3] at the chosen imgsz.
    # 2. For each detected mask, accumulate pixel counts by class index.
    # 3. Divide by the cucumber surface area (alpha-mask pixel count).
    #
    #   surface_px = int((crop_bgra[:, :, 3] > 0).sum())
    #   res = model.predict(crop_bgra[:, :, :3], verbose=False)[0]
    #   ... aggregate per class, then:
    #   rots_pct  = 100.0 * rots_px  / max(surface_px, 1)
    #   scars_pct = 100.0 * scars_px / max(surface_px, 1)
    #   category  = classify_defects(rots_pct, scars_pct)
    
    raise NotImplementedError(
        "Defects YOLOv11-seg model is not yet trained. Pass model=None to use the stub."
    )
