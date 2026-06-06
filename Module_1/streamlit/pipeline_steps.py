"""
Single-image generator API over the cucumber CV pipeline.

Yields one Step per stage so callers (the Streamlit dashboard) can render
each result as soon as it's available. Restricts to images containing
exactly one cucumber.
"""

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cv2
import matplotlib.pyplot as plt
import numpy as np
import supervision as sv
from ultralytics import YOLO

from curvature_analysis import analyze_mask, plot_curvature_summary
from grading import assign_grade

BBOX_PADDING = 0.05
IMG_SIZE = 960
CONF_THRESHOLD = 0.25
IOU_THRESHOLD = 0.7


@dataclass
class Step:
    name: str
    status: str
    data: dict = field(default_factory=dict)
    figure: Optional[plt.Figure] = None
    image: Optional[np.ndarray] = None
    message: Optional[str] = None


def _pad_xyxy(xyxy: np.ndarray, shape: tuple[int, int], frac: float) -> np.ndarray:
    h, w = shape
    x1, y1, x2, y2 = xyxy
    pad_x = (x2 - x1) * frac
    pad_y = (y2 - y1) * frac
    return np.array(
        [
            max(0, int(x1 - pad_x)),
            max(0, int(y1 - pad_y)),
            min(w, int(x2 + pad_x)),
            min(h, int(y2 + pad_y)),
        ]
    )


def run_pipeline(
    image_bgr: np.ndarray,
    *,
    model: YOLO,
) -> Iterator[Step]:
    """Yield one Step per pipeline stage.

    Raises ValueError if YOLO finds zero or more than one cucumber.
    """
    # --- Stage 1: detection ---
    result = model.predict(
        source=image_bgr,
        imgsz=IMG_SIZE,
        conf=CONF_THRESHOLD,
        iou=IOU_THRESHOLD,
        retina_masks=True,
        verbose=False,
    )[0]
    detections = sv.Detections.from_ultralytics(result)
    n = len(detections)
    if n != 1 or detections.mask is None:
        raise ValueError(
            f"Expected exactly 1 cucumber, found {n}. Try a different image."
        )

    conf = float(detections.confidence[0])
    pad_preview = _pad_xyxy(detections.xyxy[0], image_bgr.shape[:2], BBOX_PADDING)
    crop_preview = sv.crop_image(image=image_bgr, xyxy=pad_preview)
    mask_preview = sv.crop_image(
        image=detections.mask[0].astype(np.uint8), xyxy=pad_preview
    )
    roi_preview = crop_preview.copy()
    roi_preview[mask_preview == 0] = 0
    yield Step(
        name="detection",
        status="done",
        data={"num_detections": n, "confidence": conf},
        image=cv2.cvtColor(roi_preview, cv2.COLOR_BGR2RGB),
    )

    # --- Stage 2: crop ---
    xyxy = detections.xyxy[0]

    # YOLO can output binary masks withing Bounding box
    # (True = cucumber, False = background)
    mask = detections.mask[0]

    pad = _pad_xyxy(xyxy, image_bgr.shape[:2], BBOX_PADDING)

    crop_bgr = sv.crop_image(image=image_bgr, xyxy=pad)  # colour crop
    crop_mask = sv.crop_image(
        image=mask.astype(np.uint8), xyxy=pad
    )  # binary mask crop (0/1 uint8)

    # Pack colour + mask into BGRA so downstream modules share one array
    roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
    roi_bgra[:, :, 3] = crop_mask * 255  # alpha channel = mask (0 or 255)
    yield Step(
        name="crop",
        status="done",
        data={"width": int(pad[2] - pad[0]), "height": int(pad[3] - pad[1])},
        image=cv2.cvtColor(roi_bgra, cv2.COLOR_BGRA2RGBA),
    )

    # --- Stage 3: curvature ---
    curv = None
    try:
        curv = analyze_mask(crop_mask.astype(bool))
        curv_fig = plot_curvature_summary(curv, original=crop_bgr)
        yield Step(
            name="curvature",
            status="done",
            data={"ratio": float(curv["ratio"]), "category": curv["category"]},
            figure=curv_fig,
        )
        curv_cat = curv["category"].replace(" ", "_")
    except ValueError as e:
        yield Step(
            name="curvature",
            status="error",
            message=str(e),
            data={"category": "UNKNOWN"},
        )
        curv_cat = "UNKNOWN"

    # --- Stage 4: color (stub) ---
    color_grade = {
        "grade": "UNKNOWN",
        "green_pct": 0.0,
        "yellow_pct": 0.0,
        "unreliable_pct": 0.0,
    }

    # --- Stage 5: defects (stub) ---
    defects = {"category": "UNKNOWN", "rots_pct": 0.0, "scars_pct": 0.0}

    # --- Stage 6: grade ---
    grade, flags = assign_grade(
        curv_cat,
        color_grade["grade"],
        defects["category"],
        conf,
    )
    yield Step(
        name="grade",
        status="done",
        data={
            "grade": grade,
            "flags": flags,
            "confidence": conf,
            "curvature_cat": curv_cat,
            "curvature_ratio": float(curv["ratio"]) if curv is not None else None,
        },
    )
