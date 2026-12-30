
from config import load_config

CFG = load_config()

CONFIDENCE_FLOOR = CFG.grading.confidence_floor

CURVATURE_BEST = {"STRAIGHT"}
# Accept legacy defect categories from older callers.
DEFECTS_BEST = {"A", "NONE"}
DEFECTS_WORST = {"C", "SEVERE"}

COLOR_WORST = "C"
COLOR_BEST = "A"


def assign_grade(
    curvature_cat: str,
    color_grade: str,
    defects_cat: str,
    confidence: float,
) -> tuple[str, list[str]]:

    flags: list[str] = []
    if confidence < CONFIDENCE_FLOOR:
        flags.append("low_confidence")

    if "UNKNOWN" in (curvature_cat, defects_cat) or color_grade == "UNKNOWN":
        flags.append("incomplete_analysis")

    if (
        color_grade == COLOR_WORST
        or defects_cat in DEFECTS_WORST
    ):
        return "C", flags

    if (
        curvature_cat in CURVATURE_BEST
        and color_grade == COLOR_BEST
        and defects_cat in DEFECTS_BEST
    ):
        return "A", flags

    return "B", flags
