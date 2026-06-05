
import numpy as np
ROTS_WEIGHT = 2.0
SCARS_WEIGHT = 1.0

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
    if model is None:
        return {
            "rots_pct": 0.0,
            "scars_pct": 0.0,
            "category": "NONE",
            "model_loaded": False,
        }
    
    raise NotImplementedError(
        "Defects YOLOv11-seg model is not yet trained. Pass model=None to use the stub."
    )
