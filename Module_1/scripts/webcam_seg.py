"""
Live YOLOv11-seg inference on a laptop webcam.

Loads runs/weights/best.pt and runs segmentation per frame, drawing the
masks + boxes + confidence labels on top of the camera feed. No grading,
no analysis — just the raw detection visualised in real time.

Usage:
    python webcam_seg.py                 # webcam 0, default settings
    python webcam_seg.py --cam 1         # second camera
    python webcam_seg.py --imgsz 480     # smaller input for more FPS

Keys (focus the OpenCV window):
    q  — quit
    s  — save the current annotated frame to output/webcam/<timestamp>.jpg
"""

import argparse
import time
from datetime import datetime
from pathlib import Path

import cv2
import supervision as sv
from ultralytics import YOLO


WEIGHTS_PATH = Path("../../runs/cucumber_seg/weights/best.pt")
SAVE_DIR = Path("../images/output/webcam")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Live YOLOv11-seg on webcam")
    p.add_argument("--cam", type=int, default=0, help="OpenCV camera index (default 0)")
    p.add_argument("--imgsz", type=int, default=960,
                   help="YOLO inference size; smaller = faster, less accurate (default 640)")
    p.add_argument("--conf", type=float, default=0.8,
                   help="Confidence threshold (default 0.5)")
    p.add_argument("--iou", type=float, default=0.7, help="NMS IoU (default 0.7)")
    p.add_argument("--weights", type=Path, default=WEIGHTS_PATH,
                   help=f"Path to YOLO weights (default {WEIGHTS_PATH})")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    if not args.weights.exists():
        raise FileNotFoundError(f"Weights not found at {args.weights.resolve()}")

    model = YOLO(str(args.weights))
    mask_annotator = sv.MaskAnnotator()
    box_annotator = sv.BoxAnnotator()
    label_annotator = sv.LabelAnnotator()

    cap = cv2.VideoCapture(args.cam, cv2.CAP_DSHOW)  # CAP_DSHOW = fast Windows backend
    if not cap.isOpened():
        raise RuntimeError(f"Could not open camera index {args.cam}")

    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    win = "YOLOv11-seg — webcam (q: quit, s: save)"
    cv2.namedWindow(win, cv2.WINDOW_NORMAL)

    last_t = time.time()
    fps = 0.0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Frame grab failed — exiting.")
                break

            result = model.predict(
                source=frame, imgsz=args.imgsz, conf=args.conf,
                iou=args.iou, retina_masks=True, verbose=False,
            )[0]
            detections = sv.Detections.from_ultralytics(result)

            annotated = frame
            if len(detections) > 0:
                if detections.mask is not None:
                    annotated = mask_annotator.annotate(scene=annotated.copy(),
                                                        detections=detections)
                annotated = box_annotator.annotate(scene=annotated, detections=detections)
                labels = [f"cuke {c:.2f}" for c in detections.confidence]
                annotated = label_annotator.annotate(
                    scene=annotated, detections=detections, labels=labels,
                )

            # FPS smoothing
            now = time.time()
            dt = now - last_t
            last_t = now
            inst_fps = 1.0 / dt if dt > 0 else 0.0
            fps = 0.9 * fps + 0.1 * inst_fps  # EMA
            cv2.putText(annotated, f"{fps:5.1f} FPS  {len(detections)} det",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                        (0, 255, 0), 2, cv2.LINE_AA)

            cv2.imshow(win, annotated)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("s"):
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                out_path = SAVE_DIR / f"{ts}.jpg"
                cv2.imwrite(str(out_path), annotated)
                print(f"saved {out_path}")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
