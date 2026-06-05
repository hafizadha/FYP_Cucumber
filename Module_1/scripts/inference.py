"""
Module 1 orchestrator — runs the trained YOLO11s-seg model on input images,
crops each cucumber, and runs the three quality analyses (curvature, color,
defects) before fusing them into a final A/B/C grade.

Defects analysis is stubbed until the YOLOv11-seg defects model is trained;
the rest of the pipeline runs end-to-end today.
"""

from pathlib import Path
import csv
from concurrent.futures import ThreadPoolExecutor

import matplotlib
matplotlib.use("Agg")  # non-interactive backend; must precede pyplot import

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

from curvature_analysis import analyze_mask, plot_step_by_step
from color_analysis import grade_cucumber, plot_color_step_by_step
from defect_analysis import analyze_defects
from grading import assign_grade


WEIGHTS_PATH = Path("../../runs/cucumber_seg/weights/best.pt")
DEFECTS_WEIGHTS_PATH: Path | None = None
SOURCE_DIR = Path("../images/input_images")
OUTPUT_DIR = Path("../images/output")
CONF_THRESHOLD = 0.8
IOU_THRESHOLD = 0.7
IMG_SIZE = 960
BBOX_PADDING = 0.08  #

CSV_FIELDS = [
    "image", "cuke_idx", "confidence", "grade", "flags",
    "curvature_ratio", "curvature_cat",
    "color_unreliable_pct", "color_grade",
    "defects_rots_pct", "defects_scars_pct", "defects_cat",
    "roi",
]

def pad_xyxy(xyxy: np.ndarray, shape: tuple[int, int], frac: float) -> np.ndarray:
    """Expand each bbox by `frac` of its side length, clamped to image shape."""
    h, w = shape
    x1, y1, x2, y2 = xyxy.T
    pad_x = (x2 - x1) * frac
    pad_y = (y2 - y1) * frac
    x1 = np.clip(x1 - pad_x, 0, w)
    y1 = np.clip(y1 - pad_y, 0, h)
    x2 = np.clip(x2 + pad_x, 0, w)
    y2 = np.clip(y2 + pad_y, 0, h)
    return np.stack([x1, y1, x2, y2], axis=1).astype(int)


def _round_nan(x: float, ndigits: int = 4) -> float | str:
    return round(x, ndigits) if x == x else ""  # nan -> blank for CSV


def main() -> None:
    if not WEIGHTS_PATH.exists():
        raise FileNotFoundError(f"Weights not found at {WEIGHTS_PATH.resolve()}")

    rois_dir = OUTPUT_DIR / "rois"
    vis_dir = OUTPUT_DIR / "vis"
    curv_dir = OUTPUT_DIR / "curvature"
    color_dir = OUTPUT_DIR / "color"
    rois_dir.mkdir(parents=True, exist_ok=True)
    vis_dir.mkdir(parents=True, exist_ok=True)
    curv_dir.mkdir(parents=True, exist_ok=True)
    color_dir.mkdir(parents=True, exist_ok=True)

    cuke_model = YOLO(str(WEIGHTS_PATH))
    defects_model = YOLO(str(DEFECTS_WEIGHTS_PATH)) if DEFECTS_WEIGHTS_PATH else None

    image_paths = sorted(
        p for p in SOURCE_DIR.rglob("*")
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    )
    if not image_paths:
        raise FileNotFoundError(f"No images found under {SOURCE_DIR.resolve()}")

    mask_annotator = sv.MaskAnnotator()
    box_annotator = sv.BoxAnnotator()
    label_annotator = sv.LabelAnnotator()

    results = cuke_model.predict(
        source=[str(p) for p in image_paths],
        imgsz=IMG_SIZE,
        conf=CONF_THRESHOLD,
        iou=IOU_THRESHOLD,
        retina_masks=True,  # masks returned at the original image resolution
        verbose=False,
    )

    summary_rows: list[dict] = []
    for image_path, result in zip(image_paths, results):
        image = result.orig_img  # BGR, original resolution
        detections = sv.Detections.from_ultralytics(result)

        if len(detections) == 0 or detections.mask is None:
            print(f"{image_path.name}: 0 cucumber(s)")
            continue

        padded_boxes = pad_xyxy(detections.xyxy, image.shape[:2], BBOX_PADDING)

        # Step 1: crop + save BGRA ROIs (sequential I/O)
        crops: list[tuple] = []
        for i, (xyxy, mask, conf) in enumerate(
            zip(padded_boxes, detections.mask, detections.confidence)
        ):
            crop_bgr = sv.crop_image(image=image, xyxy=xyxy)
            crop_mask = sv.crop_image(image=mask.astype(np.uint8), xyxy=xyxy)
            roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
            roi_bgra[:, :, 3] = crop_mask * 255
            roi_path = rois_dir / f"{image_path.stem}_cuke{i:02d}_conf{conf:.2f}.png"
            cv2.imwrite(str(roi_path), roi_bgra)
            crops.append((i, crop_bgr, roi_bgra, crop_mask.astype(bool), float(conf), roi_path))

        # Step 2: parallel curvature + color + defects (defects currently stubbed)
        def _analyze(rec: tuple) -> dict:
            idx, crop_bgr, roi_bgra, mask_bool, conf, roi_path = rec
            try:
                curv = analyze_mask(mask_bool, roi_bgr=crop_bgr)
            except ValueError:
                curv = None
            color_grade_result = grade_cucumber(roi_bgra)
            defects = analyze_defects(roi_bgra, model=defects_model)
            return {
                "idx": idx, "crop_bgr": crop_bgr, "conf": conf, "roi_path": roi_path,
                "curv": curv, "color_grade": color_grade_result,
                "defects": defects,
            }

        with ThreadPoolExecutor() as executor:
            analyses = list(executor.map(_analyze, crops))

        # Step 3: grade + plot + collect rows (sequential — matplotlib not thread-safe)
        labels: list[str] = []
        for a, crop_rec in zip(analyses, crops):
            idx, conf, roi_path = a["idx"], a["conf"], a["roi_path"]
            curv, color_grade_result, defects = (
                a["curv"], a["color_grade"], a["defects"]
            )
            roi_bgra = crop_rec[2]

            if curv is not None:
                curv_ratio = curv["ratio"]
                curv_cat = curv["category"].replace(" ", "_")
                curv_plot_path = curv_dir / f"{image_path.stem}_cuke{idx:02d}_curvature.png"
                plot_step_by_step(curv, save_path=curv_plot_path)
            else:
                curv_ratio, curv_cat = float("nan"), "UNKNOWN"

            color_diag_path = color_dir / f"{image_path.stem}_cuke{idx:02d}_color.png"
            plot_color_step_by_step(
                roi_bgra, color_grade_result,
                save_path=color_diag_path,
            )

            grade, flags = assign_grade(
                curv_cat, color_grade_result["grade"], defects["category"], conf,
            )

            labels.append(f"cuke {conf:.2f} | {grade}")
            summary_rows.append({
                "image": image_path.name,
                "cuke_idx": idx,
                "confidence": round(conf, 4),
                "grade": grade,
                "flags": ";".join(flags),
                "curvature_ratio": _round_nan(curv_ratio),
                "curvature_cat": curv_cat,
                "color_unreliable_pct": round(color_grade_result["unreliable_pct"], 4),
                "color_grade":          color_grade_result["grade"],
                "defects_rots_pct": round(defects["rots_pct"], 4),
                "defects_scars_pct": round(defects["scars_pct"], 4),
                "defects_cat": defects["category"],
                "roi": roi_path.name,
            })

        annotated = mask_annotator.annotate(scene=image.copy(), detections=detections)
        annotated = box_annotator.annotate(scene=annotated, detections=detections)
        annotated = label_annotator.annotate(
            scene=annotated, detections=detections, labels=labels,
        )
        vis_path = vis_dir / f"{image_path.stem}_vis.jpg"
        cv2.imwrite(str(vis_path), annotated)
        grades_for_image = [r["grade"] for r in summary_rows if r["image"] == image_path.name]
        print(f"{image_path.name}: {len(detections)} cucumber(s) "
              f"[{', '.join(grades_for_image)}] -> {vis_path.name}")

    csv_path = OUTPUT_DIR / "summary.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"\nDone. {len(summary_rows)} ROI(s) written to {rois_dir.resolve()}")
    print(f"Summary: {csv_path.resolve()}")
    if defects_model is None:
        print("Note: defects analysis is STUBBED — train the defects model and set "
              "DEFECTS_WEIGHTS_PATH to enable it.")


if __name__ == "__main__":
    main()
