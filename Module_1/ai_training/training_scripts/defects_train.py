from pathlib import Path
from ultralytics import YOLO

ROOT = Path(__file__).parent.parent  # Module_1/ai_training/
DATA_YAML = ROOT / "dataset" / "defects_images" / "data.yaml"
RUNS_DIR = ROOT / "model_weights"
RUN_NAME = "defects_det"


def main() -> None:
    last_checkpoint = RUNS_DIR / RUN_NAME / "weights" / "last.pt"

    if last_checkpoint.exists():
        model = YOLO(str(last_checkpoint))
        model.train(resume=True)
    else:
        model = YOLO("yolo11s.pt")

        model.train(
            data=str(DATA_YAML),
            project=str(RUNS_DIR),
            name=RUN_NAME,

            # Training parameters
            epochs=250,
            imgsz=1024,
            batch=8,
            patience=40,
            device='cpu',
            workers=4,
            seed=0,
            plots=True,
            cos_lr=True,

            # Augmentation parameters
            close_mosaic=20,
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
