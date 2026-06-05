"""
Viva demo dashboard — segmentation and colour analysis only.

Run with:  streamlit run viva_demo_dashboard.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import streamlit as st
from PIL import Image
import supervision as sv
from ultralytics import YOLO

from color_analysis import grade_cucumber, plot_color_summary

WEIGHTS_PATH = Path("../../runs/cucumber_seg/weights/best.pt")
IMG_SIZE = 960
CONF_THRESHOLD = 0.25
IOU_THRESHOLD = 0.7

STAGE_LABELS = {
    "detection": "Step 1 — Detection",
    "crop":      "Step 2 — ROI Crop",
    "color":     "Step 3 — Colour Analysis",
}
STAGE_ORDER = list(STAGE_LABELS)


@st.cache_resource
def load_model() -> YOLO:
    return YOLO(str(WEIGHTS_PATH))


def _pad_xyxy(xyxy: np.ndarray, shape: tuple[int, int], frac: float) -> np.ndarray:
    h, w = shape
    x1, y1, x2, y2 = xyxy
    pad_x = (x2 - x1) * frac
    pad_y = (y2 - y1) * frac
    return np.array([
        max(0, int(x1 - pad_x)),
        max(0, int(y1 - pad_y)),
        min(w, int(x2 + pad_x)),
        min(h, int(y2 + pad_y)),
    ])


def _render_detection(container, conf: int, n: int, annotated_rgb: np.ndarray) -> None:
    with container:
        st.image(annotated_rgb, width=260)
        st.metric("Confidence", f"{conf:.1%}")
        st.caption(f"Detections found: {n}")


def _render_crop(container, roi_rgba: np.ndarray, w: int, h: int) -> None:
    with container:
        st.image(roi_rgba, width=180)
        st.caption(f"ROI  {w} × {h} px")


def _render_color(container, color_fig: plt.Figure, result: dict) -> None:
    with container:
        st.pyplot(color_fig, use_container_width=False)
        plt.close(color_fig)
        c1, c2, c3 = st.columns(3)
        c1.metric("Colour grade", result["grade"])
        c2.metric("Green", f"{result['green_pct']:.2f}%")
        c3.metric("Yellow", f"{result['yellow_pct']:.2f}%")
        st.caption(f"Glare: {result['unreliable_pct']:.2f}%")


def run_demo(uploaded_file) -> None:
    pil = Image.open(uploaded_file).convert("RGB")
    image_rgb = np.array(pil)
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)

    st.subheader("Uploaded image")
    st.image(image_rgb, width=320)

    col1, col2, col3 = st.columns(3)
    placeholders = {
        "detection": col1.status(STAGE_LABELS["detection"], expanded=True, state="running"),
        "crop":      col2.status(STAGE_LABELS["crop"],      expanded=True, state="running"),
        "color":     col3.status(STAGE_LABELS["color"],     expanded=True, state="running"),
    }

    model = load_model()

    # --- Stage 1: Detection ---
    result = model.predict(
        source=image_bgr, imgsz=IMG_SIZE, conf=CONF_THRESHOLD,
        iou=IOU_THRESHOLD, retina_masks=True, verbose=False,
    )[0]
    detections = sv.Detections.from_ultralytics(result)
    n = len(detections)

    if n == 0 or detections.mask is None:
        placeholders["detection"].update(
            label=STAGE_LABELS["detection"] + " — failed", state="error"
        )
        with placeholders["detection"]:
            st.error(f"No cucumber detected. Try a different image.")
        for key in ("crop", "color"):
            placeholders[key].update(label=STAGE_LABELS[key] + " — skipped", state="error")
        return

    conf = float(detections.confidence[0])
    annotated_rgb = cv2.cvtColor(result.plot(), cv2.COLOR_BGR2RGB)
    _render_detection(placeholders["detection"], conf, n, annotated_rgb)
    placeholders["detection"].update(label=STAGE_LABELS["detection"], state="complete")

    # Use first detection only
    xyxy = detections.xyxy[0]
    mask = detections.mask[0]
    pad  = _pad_xyxy(xyxy, image_bgr.shape[:2], 0.0)

    crop_bgr  = sv.crop_image(image=image_bgr,             xyxy=pad)
    crop_mask = sv.crop_image(image=mask.astype(np.uint8), xyxy=pad)

    roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
    roi_bgra[:, :, 3] = crop_mask * 255

    # --- Stage 2: ROI Crop ---
    roi_rgba = cv2.cvtColor(roi_bgra, cv2.COLOR_BGRA2RGBA)
    _render_crop(
        placeholders["crop"],
        roi_rgba,
        int(pad[2] - pad[0]),
        int(pad[3] - pad[1]),
    )
    placeholders["crop"].update(label=STAGE_LABELS["crop"], state="complete")

    # --- Stage 3: Colour Analysis ---
    try:
        color_result = grade_cucumber(roi_bgra)
    except ValueError as e:
        placeholders["color"].update(
            label=STAGE_LABELS["color"] + " — failed", state="error"
        )
        with placeholders["color"]:
            st.error(str(e))
        return

    color_fig = plot_color_summary(roi_bgra, color_result)
    _render_color(placeholders["color"], color_fig, color_result)
    placeholders["color"].update(label=STAGE_LABELS["color"], state="complete")


def main() -> None:
    st.set_page_config(
        page_title="Cucumber Colour Grading — Viva Demo",
        page_icon="🥒",
        layout="wide",
    )
    st.title("Cucumber Grading — Segmentation & Colour Analysis")
    st.caption(
        "FYP 1 Viva Demo  |  University of Malaya  |  Department of Artificial Intelligence"
    )

    uploaded = st.file_uploader(
        "Upload a cucumber image", type=["jpg", "jpeg", "png"]
    )
    if uploaded is not None:
        run_demo(uploaded)


if __name__ == "__main__":
    main()
