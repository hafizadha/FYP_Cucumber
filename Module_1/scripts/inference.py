from pathlib import Path
import csv
from concurrent.futures import ThreadPoolExecutor

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

from config import load_config
from color_analysis import grade_cucumber, color_zone_overlay_bgr
from curvature_analysis import analyze_mask, plot_curvature_summary
from defect_analysis import analyze_defects, get_defect_model
from grading import assign_grade
from mask_utils import clean_mask

CFG = load_config()

CSV_FIELDS = [
    "image", "cuke_idx", "confidence", "grade", "flags",
    "curvature_ratio", "curvature_cat", "spine_length_px",
    "color_grade", "green_pct", "yellow_pct", "glare_pct",
    "defects_cat", "rot_pct", "scar_pct",
    "roi",
]


def main() -> None:
    paths = CFG.paths
    if not paths.cucumber_seg.exists():
        raise FileNotFoundError(f"Cucumber weights not found at {paths.cucumber_seg}")
    if not paths.defect_seg.exists():
        raise FileNotFoundError(f"Defect weights not found at {paths.defect_seg}")

    rois_dir = paths.output_dir / "rois"
    vis_dir = paths.output_dir / "vis"
    curv_dir = paths.output_dir / "curvature"
    color_dir = paths.output_dir / "color"
    for d in (rois_dir, vis_dir, curv_dir, color_dir):
        d.mkdir(parents=True, exist_ok=True)

    cuke_model = YOLO(str(paths.cucumber_seg))
    defect_model = get_defect_model()

    image_paths = sorted(
        p for p in paths.input_images.rglob("*")
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
    )
    if not image_paths:
        raise FileNotFoundError(f"No images found under {paths.input_images}")

    mask_annotator = sv.MaskAnnotator()
    box_annotator = sv.BoxAnnotator()
    label_annotator = sv.LabelAnnotator()

    results = cuke_model.predict(
        source=[str(p) for p in image_paths],
        imgsz=CFG.inference.imgsz,
        conf=CFG.inference.conf,
        iou=CFG.inference.iou,
        retina_masks=CFG.inference.retina_masks,
        verbose=False,
    )

    summary_rows: list[dict] = []
    for image_path, result in zip(image_paths, results):
        image = result.orig_img  # BGR, original resolution
        detections = sv.Detections.from_ultralytics(result)

        if len(detections) == 0 or detections.mask is None:
            print(f"{image_path.name}: 0 cucumber(s)")
            continue

        # Step 1: crop + save BGRA ROIs (cleaned mask -> alpha)
        crops: list[tuple] = []
        for i in range(len(detections)):
            xyxy = detections.xyxy[i]
            conf = float(detections.confidence[i])

            crop_bgr = sv.crop_image(image=image, xyxy=xyxy)
            crop_mask = clean_mask(
                sv.crop_image(image=detections.mask[i].astype(np.uint8), xyxy=xyxy)
                .astype(bool)
            )

            roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
            roi_bgra[:, :, 3] = crop_mask.astype(np.uint8) * 255
            roi_path = rois_dir / f"{image_path.stem}_cuke{i:02d}_conf{conf:.2f}.png"
            cv2.imwrite(str(roi_path), roi_bgra)
            crops.append((i, crop_bgr, roi_bgra, crop_mask, conf, roi_path))

        # Step 2: curvature + colour analysis
        def _analyze(rec: tuple) -> dict:
            idx, crop_bgr, roi_bgra, mask_bool, conf, roi_path = rec
            try:
                curv = analyze_mask(mask_bool, roi_bgr=crop_bgr)
            except ValueError:
                curv = None
            try:
                color = grade_cucumber(roi_bgra)
            except ValueError:
                color = None
            return {
                "idx": idx, "crop_bgr": crop_bgr, "roi_bgra": roi_bgra,
                "mask_bool": mask_bool, "conf": conf, "roi_path": roi_path,
                "curv": curv, "color": color,
            }

        with ThreadPoolExecutor() as executor:
            analyses = list(executor.map(_analyze, crops))

        # Step 3: defects (model) + grade + plot (sequential)
        labels: list[str] = []
        for a in analyses:
            idx, conf, roi_path = a["idx"], a["conf"], a["roi_path"]
            crop_bgr, mask_bool = a["crop_bgr"], a["mask_bool"]
            curv, color = a["curv"], a["color"]

            if curv is not None:
                curv_ratio, curv_cat = curv.ratio, curv.category
                spine_length = _round_nan(curv.spine_length, 1)
                curv_plot_path = curv_dir / f"{image_path.stem}_cuke{idx:02d}_curvature.png"
                fig = plot_curvature_summary(curv)
                try:
                    fig.savefig(curv_plot_path, dpi=150, bbox_inches="tight")
                finally:
                    plt.close(fig)
            else:
                curv_ratio, curv_cat = float("nan"), "UNKNOWN"
                spine_length = ""

            if color is not None:
                color_grade = color["grade"]
                green_pct, yellow_pct, glare_pct = (
                    color["green_pct"], color["yellow_pct"], color["glare_pct"],
                )
                color_plot_path = color_dir / f"{image_path.stem}_cuke{idx:02d}_color.png"
                cv2.imwrite(str(color_plot_path), color_zone_overlay_bgr(a["roi_bgra"]))
            else:
                color_grade = "UNKNOWN"
                green_pct = yellow_pct = glare_pct = float("nan")

            defects = analyze_defects(crop_bgr, mask_bool, defect_model)
            defects_cat = defects["category"]
            rot_pct, scar_pct = defects["rot_pct"], defects["scar_pct"]

            grade, flags = assign_grade(curv_cat, color_grade, defects_cat, conf)

            labels.append(f"cuke {conf:.2f} | {grade}")
            summary_rows.append({
                "image": image_path.name,
                "cuke_idx": idx,
                "confidence": round(conf, 4),
                "grade": grade,
                "flags": ";".join(flags),
                "curvature_ratio": _round_nan(curv_ratio),
                "curvature_cat": curv_cat,
                "spine_length_px": spine_length,
                "color_grade": color_grade,
                "green_pct": _round_nan(green_pct),
                "yellow_pct": _round_nan(yellow_pct),
                "glare_pct": _round_nan(glare_pct),
                "defects_cat": defects_cat,
                "rot_pct": _round_nan(rot_pct),
                "scar_pct": _round_nan(scar_pct),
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
        defects_for_image = [r["defects_cat"] for r in summary_rows if r["image"] == image_path.name]
        print(f"{image_path.name}: {len(detections)} cucumber(s) "
              f"[{', '.join(grades_for_image)}] defects [{', '.join(defects_for_image)}] "
              f"-> {vis_path.name}")

    csv_path = paths.output_dir / "summary.csv"
    with csv_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(summary_rows)

    print(f"\nDone. {len(summary_rows)} ROI(s) written to {rois_dir.resolve()}")
    print(f"Summary: {csv_path.resolve()}")


def _round_nan(x: float, ndigits: int = 4) -> float | str:
    return round(x, ndigits) if x == x else ""  


if __name__ == "__main__":
    main()
