"""Single-photo walkthrough of Module 1 with masked defect inference."""
import base64
from html import escape
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
cache = HERE / ".cache"
cache.mkdir(exist_ok=True)
for key in ("NUMBA_CACHE_DIR", "MPLCONFIGDIR", "YOLO_CONFIG_DIR"):
    os.environ[key] = str(cache)
sys.dont_write_bytecode = True

import cv2
import numpy as np
import streamlit as st
import supervision as sv
from PIL import Image
from ultralytics import YOLO

from demo_pipeline.color_analysis import color_zone_overlay_bgr, grade_cucumber
from demo_pipeline.config import load_config
from demo_pipeline.curvature_analysis import analyze_mask
from demo_pipeline.defect_analysis import analyze_defects, get_defect_model
from demo_pipeline.grading import assign_grade
from demo_pipeline.mask_utils import clean_mask

cfg = load_config()


@st.cache_resource
def cucumber_model():
    return YOLO(str(cfg.paths.cucumber_seg))


def show_sequence(stages):
    cards = []
    for image, caption in stages:
        if image is None:
            content = '<strong class="outcome">' + escape(caption) + '</strong>'
        else:
            height, width = image.shape[:2]
            scale = min(200 / width, 180 / height, 1)
            preview = cv2.resize(image, (max(1, round(width * scale)), max(1, round(height * scale))),
                                 interpolation=cv2.INTER_AREA)
            _, encoded = cv2.imencode(".png", preview)
            data = base64.b64encode(encoded).decode("ascii")
            content = (f'<div class="preview"><img src="data:image/png;base64,{data}" '
                       f'alt="{escape(caption, quote=True)}"></div><figcaption>{escape(caption)}</figcaption>')
        cards.append(f"<figure>{content}</figure>")
    arrow = '<span class="arrow" aria-hidden="true">→</span>'
    st.html("""
        <style>
        .cv-sequence {display:flex; align-items:flex-start; overflow-x:auto; padding-bottom:.6rem}
        .cv-sequence figure {flex:1 0 132px; max-width:200px; margin:0; text-align:center}
        .cv-sequence .preview, .cv-sequence .outcome {height:180px; display:grid; place-items:center}
        .cv-sequence img {max-width:100%; max-height:180px; object-fit:contain}
        .cv-sequence figcaption {margin-top:.4rem; font-size:.88rem; line-height:1.35}
        .cv-sequence .arrow {flex:none; line-height:180px; padding:0 .35rem; font-size:1.4rem}
        </style>
    """ + '<div class="cv-sequence" tabindex="0" aria-label="Analysis steps">' + arrow.join(cards) + '</div>')


def curvature_stages(metrics, isolated):
    base = isolated // 2
    width = max(1, max(base.shape[:2]) // 230)
    path = metrics.path[:, ::-1].astype(np.int32)
    skeleton = cv2.dilate(metrics.full_skeleton.astype(np.uint8),
                          np.ones((width, width), np.uint8))
    view = base.copy()
    view[skeleton > 0] = (255, 170, 0)
    cv2.polylines(view, [path], False, (0, 0, 255), width, cv2.LINE_AA)
    yield view.copy(), "2 · Skeletonize the mask. Red traces the longest path. Blue marks other branches."

    start, end = path[0], path[-1]
    cv2.line(view, start, end, (255, 255, 255), width, cv2.LINE_AA)
    for point in (start, end):
        cv2.circle(view, point, 3 * width, (0, 220, 0), -1, cv2.LINE_AA)
    yield view.copy(), f"3 · Join the endpoints. The white chord measures {metrics.chord:.1f} px."

    direction = (end - start) / metrics.chord
    for point in path[::max(1, len(path) // 12)]:
        foot = start + np.dot(point - start, direction) * direction
        cv2.line(view, point, np.rint(foot).astype(np.int32), (255, 200, 0), width, cv2.LINE_AA)
    yield view, (f"4 · Compute perpendicular distances by cross product. Blue lines show a sample. "
                 f"RMS across all path points is {metrics.rms:.2f} px.")


def show_colour_stages(photo, crop, mask, roi):
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV_FULL)
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2Lab)
    # Map each space's three components to display RGB as a false-colour composite.
    hsv[~mask] = 0
    lab[~mask] = 0
    show_sequence([
        (photo, "Original upload"),
        (cv2.cvtColor(hsv, cv2.COLOR_RGB2BGR), "1 · HSV composite"),
        (cv2.cvtColor(lab, cv2.COLOR_RGB2BGR), "2 · CIELAB composite"),
        (color_zone_overlay_bgr(roi, cfg), "3 · Surface classification"),
    ])
    st.caption("HSV and CIELAB use false colour to show all three components together. "
               "In the classification, green and yellow mark skin colour, grey marks glare, "
               "and black is outside the evaluated surface.")


def grade_one(photo, detections, i, analysis):
    box = detections.xyxy[i]
    confidence = float(detections.confidence[i])
    crop = sv.crop_image(image=photo, xyxy=box)
    raw = sv.crop_image(image=detections.mask[i].astype(np.uint8), xyxy=box)
    mask = clean_mask(raw)
    isolated = crop.copy()
    isolated[~mask] = 0

    if analysis in ("Curvature", "Final grade"):
        try:
            m = analyze_mask(mask, roi_bgr=isolated)
        except ValueError as exc:
            shape = "UNKNOWN"
            if analysis == "Curvature":
                show_sequence([(photo, "Original upload"), (mask.astype(np.uint8) * 255, "1 · Cleaned YOLO mask")])
            st.warning(str(exc))
        else:
            shape = m.category
            if analysis == "Curvature":
                letter = {"STRAIGHT": "A", "SLIGHTLY_CROOKED": "B", "CROOKED": "C"}[shape]
                low, high = cfg.curvature.straight_threshold, cfg.curvature.crooked_threshold
                show_sequence([
                    (photo, "Original upload"),
                    (mask.astype(np.uint8) * 255, "1 · Clean the YOLO binary mask"),
                    *curvature_stages(m, isolated),
                    (None, f"5 · Grade {letter} — {shape.replace('_', ' ').lower()}"),
                ])
                st.write(f"RMS ÷ chord = {m.rms:.2f} / {m.chord:.2f} = **{m.ratio:.4f}**.")
                st.caption(f"A below {low:g} · B from {low:g} to below {high:g} · C from {high:g}")

    if analysis in ("Colour", "Final grade"):
        roi = cv2.cvtColor(crop, cv2.COLOR_BGR2BGRA)
        roi[:, :, 3] = mask.astype(np.uint8) * 255
        if analysis == "Colour":
            show_colour_stages(photo, crop, mask, roi)
        try:
            colour = grade_cucumber(roi, cfg=cfg)
        except ValueError as exc:
            tone = "UNKNOWN"
            st.warning(str(exc))
        else:
            tone = colour["grade"]
            if analysis == "Colour":
                st.write(f"Green **{colour['green_pct']}%** · Yellow **{colour['yellow_pct']}%** · "
                         f"Glare **{colour['glare_pct']}%** · Colour grade **{tone}**")

    if analysis in ("Defects", "Final grade"):
        defects = analyze_defects(crop, mask, get_defect_model(), include_vis=(analysis == "Defects"))
        severity = defects["category"]
        if analysis == "Defects":
            show_sequence([
                (photo, "Original upload"),
                (isolated, "Defect model input"),
                (defects["vis"], "Predictions inside the cucumber mask"),
            ])
            st.write(f"Rot **{defects['rot_pct']}%** · Scars **{defects['scar_pct']}%** · Severity **{severity}**")
            d = cfg.defects
            st.caption(f"Scar coverage: A at ≤ {d.scar_major_pct:g}%, B above {d.scar_major_pct:g}% "
                       f"through {d.scar_severe_pct:g}%, C above {d.scar_severe_pct:g}%. "
                       f"Any rot limits the defect grade to B, and rot ≥ {d.rot_severe_pct:g}% gives C.")

    if analysis == "Final grade":
        grade, flags = assign_grade(shape, tone, severity, confidence)
        show_sequence([(photo, "Original upload"), (None, f"Final grade — {grade}")])
        st.write(f"Shape **{shape}** · Colour **{tone}** · Defects **{severity}**")
        st.write({"A": "Straight shape, colour A and no graded defects meet all three requirements for A.",
                  "B": "No criterion forces C, but at least one requirement for A was unmet or unavailable.",
                  "C": "A crooked shape, colour C or severe defects each force grade C."}[grade])
        if flags:
            st.warning(", ".join(flags))


def run_analysis(upload, analysis):
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as img:
            if img.width * img.height > 16_000_000:
                st.error("Choose a photo up to 16 megapixels.")
                return
        photo = cv2.imdecode(np.frombuffer(upload.getbuffer(), np.uint8), cv2.IMREAD_COLOR)
        if photo is None:
            raise ValueError
    except (ValueError, OSError, Image.DecompressionBombError, cv2.error):
        st.error("Choose a valid JPEG, PNG or WebP photo.")
        return

    s = cfg.inference
    with st.spinner("Detecting cucumbers…"):
        result = cucumber_model().predict(photo, imgsz=s.imgsz, conf=s.conf, iou=s.iou,
                                          retina_masks=s.retina_masks, verbose=False)[0]
        detections = sv.Detections.from_ultralytics(result)
    if not len(detections) or detections.mask is None:
        show_sequence([(photo, "Original upload")])
        st.warning("No cucumber detected. Try a clearer photo of the whole cucumber.")
        return
    for i in range(len(detections)):
        if len(detections) > 1:
            st.divider()
            st.header(f"Cucumber {i + 1} of {len(detections)}")
        grade_one(photo, detections, i, analysis)


st.set_page_config(layout="wide")
st.title("Module 1 · Cucumber grading")
analyses = ["Curvature", "Colour", "Defects", "Final grade"]
tabs = st.tabs(analyses, key="analysis", on_change="rerun")
for analysis, tab in zip(analyses, tabs):
    with tab:
        if analysis == "Final grade":
            st.caption("Upload one photo to combine curvature, colour and defects into a final grade.")
        upload = st.file_uploader(
            f"Upload a cucumber photo for {analysis.lower()}",
            type=["jpg", "jpeg", "png", "webp"],
            key=f"upload_{analysis}",
        )
        if tab.open and upload is not None:
            run_analysis(upload, analysis)
