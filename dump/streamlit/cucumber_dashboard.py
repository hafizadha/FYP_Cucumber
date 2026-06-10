"""
Cucumber grading pipeline — viva demo dashboard.

Displays: segmentation → ROI crop → curvature analysis → final grade.

Run with:  streamlit run cucumber_dashboard.py
"""

from datetime import datetime
from pathlib import Path
from uuid import uuid4

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image
from ultralytics import YOLO

from dump.streamlit.dashboard_db import init_db, insert_inference, recent_inferences
from dump.streamlit.pipeline_steps import Step, run_pipeline

WEIGHTS_PATH = Path(__file__).resolve().parents[2] / "model_weights/cucumber_seg/weights/best.pt"
THUMBNAIL_DIR = Path("../images/output/dashboard_rois")
THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)

STAGE_LABELS = {
    "detection": "Step 1 — Detection",
    "crop": "Step 2 — ROI Crop",
    "curvature": "Step 3 — Curvature",
    "grade": "Step 4 — Final Grade",
}
STAGE_ORDER = list(STAGE_LABELS)


@st.cache_resource
def load_model() -> YOLO:
    return YOLO(str(WEIGHTS_PATH))


def _render_data(step: Step) -> None:
    """Render step.data as metric cards instead of raw JSON."""
    d = step.data
    if step.name == "detection":
        st.metric("Confidence", f"{d['confidence']:.1%}")
        st.caption(f"Detections found: {d['num_detections']}")
    elif step.name == "crop":
        st.caption(f"ROI  {d['width']} × {d['height']} px")
    elif step.name == "curvature":
        c1, c2 = st.columns(2)
        c1.metric("Shape", d["category"])
        c2.metric("Curvature index", f"{d['ratio'] * 100:.2f}%")
    elif step.name == "grade":
        st.metric("Final grade", d["grade"])
        flags = d.get("flags", [])
        if flags:
            st.markdown("**Flags:** " + ", ".join(flags))
        ratio = d.get("curvature_ratio")
        curv_str = (
            f"{d['curvature_cat']}  ({ratio * 100:.2f}%)"
            if ratio is not None
            else d["curvature_cat"]
        )
        st.caption(f"Confidence: {d['confidence']:.1%}")
        st.caption(f"Curvature: {curv_str}")


def render_step(container, step: Step) -> None:
    """Render a Step into a Streamlit status container."""
    with container:
        if step.message:
            (st.warning if step.status == "error" else st.info)(step.message)
        if step.image is not None:
            st.image(step.image, width=180)
        if step.figure is not None:
            st.pyplot(step.figure, use_container_width=False)
            plt.close(step.figure)
        if step.data:
            _render_data(step)


def save_thumbnail(roi_rgba: np.ndarray) -> Path:
    """Save the ROI to output/dashboard_rois/ and return its path."""
    out = THUMBNAIL_DIR / f"{uuid4().hex}.png"
    bgra = cv2.cvtColor(roi_rgba, cv2.COLOR_RGBA2BGRA)
    cv2.imwrite(str(out), bgra)
    return out


def run_inference_view(uploaded_file) -> None:
    """Render the live inference view for a freshly uploaded file."""
    pil = Image.open(uploaded_file).convert("RGB")
    image_rgb = np.array(pil)
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)

    st.subheader("Uploaded image")

    # 2 rows × 2 columns: detection | crop / curvature | grade
    row1 = st.columns(2)
    row2 = st.columns(2)
    grid_cells = row1 + row2
    placeholders = {
        stage: cell.status(STAGE_LABELS[stage], expanded=True, state="running")
        for stage, cell in zip(STAGE_ORDER, grid_cells)
    }

    model = load_model()
    crop_step = None
    final_step = None
    completed = set()
    try:
        for step in run_pipeline(image_bgr, model=model):
            if step.name not in placeholders:
                continue
            container = placeholders[step.name]
            render_step(container, step)
            container.update(
                label=STAGE_LABELS[step.name],
                state="complete" if step.status == "done" else "error",
            )
            completed.add(step.name)
            if step.name == "crop":
                crop_step = step
            if step.name == "grade":
                final_step = step
    except ValueError as e:
        st.error(str(e))
        return

    for stage in STAGE_ORDER:
        if stage not in completed:
            placeholders[stage].update(
                label=STAGE_LABELS[stage] + " — skipped", state="error"
            )

    if final_step is None or crop_step is None or crop_step.image is None:
        return
    thumb = save_thumbnail(crop_step.image)
    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "source_filename": uploaded_file.name,
        "thumbnail_path": str(thumb),
        "confidence": final_step.data["confidence"],
        "grade": final_step.data["grade"],
        "flags": ";".join(final_step.data.get("flags", [])),
        "curvature_ratio": final_step.data.get("curvature_ratio"),
        "curvature_cat": final_step.data.get("curvature_cat"),
    }
    try:
        insert_inference(record)
    except Exception as e:
        st.error(f"Failed to save to history: {e}")


def history_view() -> None:
    """Render the past-gradings panel: sortable table with thumbnails."""
    st.subheader("Past gradings")
    if st.button("↻ Refresh"):
        st.rerun()

    rows = recent_inferences(limit=50)
    if not rows:
        st.info("No past gradings yet")
        return

    df = pd.DataFrame(rows)
    display_cols = [
        "thumbnail_path",
        "ts",
        "source_filename",
        "grade",
        "curvature_cat",
        "flags",
    ]
    df = df[[c for c in display_cols if c in df.columns]]
    st.dataframe(
        df,
        column_config={
            "thumbnail_path": st.column_config.ImageColumn("Thumbnail", width="small"),
            "ts": st.column_config.TextColumn("Time"),
            "source_filename": st.column_config.TextColumn("File"),
            "grade": st.column_config.TextColumn("Grade", width="small"),
            "curvature_cat": st.column_config.TextColumn("Curvature"),
            "flags": st.column_config.TextColumn("Flags"),
        },
        hide_index=True,
        use_container_width=True,
    )


def main() -> None:
    st.set_page_config(
        page_title="Cucumber Grading — Viva Demo", page_icon="🥒", layout="wide"
    )
    init_db()

    uploaded = st.file_uploader("Upload a cucumber image", type=["jpg", "jpeg", "png"])
    if uploaded is not None:
        run_inference_view(uploaded)

    st.divider()
    history_view()


if __name__ == "__main__":
    main()
