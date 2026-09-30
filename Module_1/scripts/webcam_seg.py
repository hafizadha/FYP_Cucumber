import argparse
import queue
import threading
import time
from datetime import datetime
from pathlib import Path
import sys

import cv2
import numpy as np
import supervision as sv
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import load_config
from curvature_analysis import analyze_mask
from mask_utils import clean_mask

CFG = load_config()
WEIGHTS_PATH = CFG.paths.cucumber_seg
SAVE_DIR = CFG.paths.output_dir / "webcam"
ANALYSIS_EVERY_N = 15

# --- Background Processing Setup ---
# A simple queue and global variable replace the bulky AnalysisWorker class
analysis_queue = queue.Queue(maxsize=1)
latest_metrics = None

def worker_loop():
    global latest_metrics
    while True:
        crop_bgr, mask_bool = analysis_queue.get()
        try:
            latest_metrics = analyze_mask(mask_bool, roi_bgr=crop_bgr)
        except Exception:
            pass

threading.Thread(target=worker_loop, daemon=True).start()

# --- Overlay Helpers ---
def draw_overlays(frame, detections, best_idx, crop):
    global latest_metrics
    
    # 1. Draw Metrics
    if latest_metrics:
        x1, y1 = int(detections.xyxy[best_idx][0]), int(detections.xyxy[best_idx][1])
        colors = {"STRAIGHT": (0, 200, 0), "SLIGHTLY CROOKED": (0, 180, 220), "CROOKED": (0, 60, 220)}
        color = colors.get(latest_metrics.category, (200, 200, 200))
        
        lines = [
            f"Cat: {latest_metrics.category}",
            f"RMS/L: {latest_metrics.ratio * 100:.2f}%",
            f"RMS: {latest_metrics.rms:.1f}px",
            f"Length: {latest_metrics.spine_length:.1f}px"
        ]
        
        for i, line in enumerate(lines):
            y = max(y1 - 85, 4) + (i * 20)
            # Black outline then colored text
            cv2.putText(frame, line, (x1 + 2, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(frame, line, (x1 + 2, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1, cv2.LINE_AA)

    # 2. Draw ROI Inset (Bottom Right)
    if crop is not None:
        fh, fw = frame.shape[:2]
        scale = min(180 / crop.shape[0], (fw // 2) / crop.shape[1])
        inset = cv2.resize(crop, (0, 0), fx=scale, fy=scale)
        ih, iw = inset.shape[:2]
        
        frame[fh - ih - 8 : fh - 8, fw - iw - 8 : fw - 8] = inset
        cv2.rectangle(frame, (fw - iw - 10, fh - ih - 10), (fw - 6, fh - 6), (200, 200, 200), 2)
        cv2.putText(frame, "ROI", (fw - iw - 4, fh - ih + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

# --- Main Logic ---
def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cam", type=int, default=0)
    p.add_argument("--imgsz", type=int, default=960)
    args = p.parse_args()

    model = YOLO(WEIGHTS_PATH)
    cap = cv2.VideoCapture(args.cam, cv2.CAP_DSHOW)
    SAVE_DIR.mkdir(parents=True, exist_ok=True)
    
    mask_ann = sv.MaskAnnotator()
    box_ann = sv.BoxAnnotator()
    label_ann = sv.LabelAnnotator()
    
    last_crop, frame_idx, fps, last_t = None, 0, 0.0, time.time()
    
    while cap.isOpened():
        ok, frame = cap.read()
        if not ok: break

        res = model.predict(frame, imgsz=args.imgsz, conf=0.8, iou=0.7, retina_masks=True, verbose=False)[0]
        dets = sv.Detections.from_ultralytics(res)
        annotated = frame.copy()

        if len(dets) > 0 and dets.mask is not None:
            # Annotations
            annotated = mask_ann.annotate(scene=annotated, detections=dets)
            annotated = box_ann.annotate(scene=annotated, detections=dets)
            annotated = label_ann.annotate(scene=annotated, detections=dets, labels=[f"cuke {c:.2f}" for c in dets.confidence])

            best_idx = int(np.argmax(dets.confidence))
            
            # Crop & Queue for Analysis
            if frame_idx % ANALYSIS_EVERY_N == 0:
                xyxy = dets.xyxy[best_idx]
                crop_bgr = sv.crop_image(image=frame, xyxy=xyxy)
                crop_mask = clean_mask(
                    sv.crop_image(image=dets.mask[best_idx].astype(np.uint8), xyxy=xyxy)
                    .astype(bool)
                )

                last_crop = crop_bgr.copy()
                last_crop[~crop_mask] = 0  # Blackout background

                try: 
                    analysis_queue.put_nowait((crop_bgr.copy(), crop_mask))
                except queue.Full: 
                    pass # Drop frame if worker is busy

            draw_overlays(annotated, dets, best_idx, last_crop)

        # FPS Counter
        dt, last_t = time.time() - last_t, time.time()
        fps = 0.9 * fps + 0.1 * (1 / max(dt, 0.001))
        cv2.putText(annotated, f"{fps:.1f} FPS", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.imshow("Webcam YOLOv11-seg", annotated)
        frame_idx += 1
        
        # Key handlers
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'): break
        elif key == ord('s'):
            filepath = SAVE_DIR / f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            cv2.imwrite(str(filepath), annotated)
            print(f"Saved: {filepath}")

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()