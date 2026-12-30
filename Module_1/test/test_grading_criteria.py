from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from color_analysis import grade_cucumber
from config import load_config
from defect_analysis import _categorize
from grading import assign_grade


@pytest.mark.parametrize(("yellow_pixels", "grade"), [(5, "A"), (6, "B"), (32, "B"), (33, "C")])
def test_colour_boundaries(yellow_pixels, grade):
    crop = np.full((10, 10, 4), [0, 200, 0, 255], dtype=np.uint8)
    crop.reshape(-1, 4)[:yellow_pixels] = [0, 200, 200, 255]
    assert grade_cucumber(crop)["grade"] == grade


@pytest.mark.parametrize(("rot", "scar", "grade"), [
    (5, 5, "A"), (5.01, 0, "C"), (100, 0, "C"), (0, 5.01, "B"),
    (5, 33, "B"), (0, 33.01, "C"), (5.01, 5.01, "C"),
])
def test_defect_boundaries(rot, scar, grade):
    assert _categorize(rot, scar, load_config()) == grade


@pytest.mark.parametrize(("colour", "defects", "grade"), [
    ("A", "A", "B"), ("B", "B", "B"), ("C", "A", "C"), ("A", "C", "C"),
])
def test_crooked_grade(colour, defects, grade):
    assert assign_grade("CROOKED", colour, defects, 1.0) == (grade, [])
