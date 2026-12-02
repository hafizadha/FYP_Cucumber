from pathlib import Path
import sys

from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from config import load_config

CFG = load_config()


def main() -> None:
    training_settings = CFG.training
    last_checkpoint = training_settings.project_dir / training_settings.defects_run / "weights" / "last.pt"

    if last_checkpoint.exists():
        model = YOLO(str(last_checkpoint))
        model.train(resume=True)
    else:
        model = YOLO(training_settings.defects_base)  # segmentation base (matches defect_seg.pt)

        model.train(
            data=str(training_settings.defects_dataset),
            project=str(training_settings.project_dir),
            name=training_settings.defects_run,

            # Training parameters
            epochs=250,
            imgsz=1024,
            batch=8,
            patience=40,
            device=0,
            workers=4,
            seed=0,
            plots=True,
            cos_lr=True,

            # Augmentation parameters
            close_mosaic=20,
            mask_ratio=2,
            overlap_mask=False,
            copy_paste=0.3,
            mixup=0.15,
            hsv_h=0.015,
            hsv_s=0.7,
            hsv_v=0.4,
            degrees=10.0,
            scale=0.5,
        )


if __name__ == "__main__":
    main()
