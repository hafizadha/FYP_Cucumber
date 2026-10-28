from pathlib import Path
import sys

from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from config import load_config

CFG = load_config()


def main() -> None:

    
    weights = CFG.paths.defect_seg
    if not weights.exists():
        raise FileNotFoundError(f"No weights found at: {weights}")

    model = YOLO(str(weights))

    metrics = model.val(
        data=str(CFG.training.defects_dataset),
        split="test",
        imgsz=1024,
        batch=8,
        device='cpu',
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
