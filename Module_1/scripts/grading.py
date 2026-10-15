
from config import load_config

CFG = load_config()

CONFIDENCE_FLOOR = CFG.grading.confidence_floor

CURVATURE_BEST = {"STRAIGHT"}
CURVATURE_WORST = {"CROOKED"}

# Defect categories: NONE (best), MINOR/MAJOR (Grade B ceiling), SEVERE (worst).
# MINOR/MAJOR are intentionally absent from both sets — they fall through to the
# default Grade B in the rules below.
DEFECTS_BEST = {"NONE"}
DEFECTS_WORST = {"SEVERE"}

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
        curvature_cat in CURVATURE_WORST
        or color_grade == COLOR_WORST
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
