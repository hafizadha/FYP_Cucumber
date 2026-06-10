from pathlib import Path
from ultralytics import YOLO

ROOT = Path(__file__).parent.parent 
DATA_YAML = ROOT / "dataset" / "cucumber_images" / "data.yaml"
BEST_WEIGHTS = ROOT / "model_weights" / "cucumber_seg" / "weights" / "best.pt"


def main() -> None:
    if not BEST_WEIGHTS.exists():
        raise FileNotFoundError(f"No weights found at: {BEST_WEIGHTS}")

    model = YOLO(str(BEST_WEIGHTS))

    metrics = model.val(
        data=str(DATA_YAML),
        split="test",
        imgsz=960,
        batch=8,
        device=0,
        workers=4,
        plots=True,
        save_json=True,
    )

    print(f"  mAP50       : {metrics.seg.map50:.4f}")
    print(f"  mAP50-95    : {metrics.seg.map:.4f}")
    print(f"  Precision   : {metrics.seg.mp:.4f}")
    print(f"  Recall      : {metrics.seg.mr:.4f}")


if __name__ == "__main__":
    main()
