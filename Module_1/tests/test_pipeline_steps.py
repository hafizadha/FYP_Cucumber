from pathlib import Path
import cv2
import pytest

from pipeline_steps import Step, run_pipeline

WEIGHTS = Path("runs/weights/best.pt")


def test_step_dataclass_defaults():
    s = Step(name="x", status="running")
    assert s.data == {}
    assert s.figure is None
    assert s.image is None
    assert s.message is None


@pytest.mark.skipif(not WEIGHTS.exists(), reason="YOLO weights not available")
def test_run_pipeline_yields_six_steps_in_order():
    from ultralytics import YOLO
    images = (
        sorted(Path("input_images").rglob("*.jpg"))
        + sorted(Path("input_images").rglob("*.jpeg"))
        + sorted(Path("input_images").rglob("*.png"))
    )
    if not images:
        pytest.skip("No input images available under input_images/")
    model = YOLO(str(WEIGHTS))

    chosen = None
    for img_path in images:
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        try:
            steps = list(run_pipeline(img, model=model))
            chosen = (img_path, steps)
            break
        except ValueError:
            continue
    if chosen is None:
        pytest.skip("No image with exactly one cucumber detection")

    _, steps = chosen
    assert [s.name for s in steps] == [
        "detection", "crop", "curvature", "color", "defects", "grade",
    ]
    grade_data = steps[-1].data
    assert grade_data["grade"] in {"A", "B", "C"}
    assert isinstance(grade_data["flags"], list)
