"""
Rule-based grade fusion (veto logic).

     1. If any criterion is at its WORST level (CROOKED, colour grade C, or
        SEVERE defects), the cucumber is automatically downgraded to C.
     2. If all three criteria are at their BEST levels simultaneously
        (STRAIGHT, colour grade A, NONE defects), the grade is A.
     3. Anything else lands in B — this includes MINOR/MAJOR defects and
        SLIGHTLY_CROOKED curvature, which act as a "Grade B ceiling".

A criterion that returns UNKNOWN (e.g. colour rejected for excessive
glare/shadow) does not veto the grade — it only adds the ``incomplete_analysis``
flag and falls through to the remaining criteria.

Includes flags for certain cases:
    - low_confidence       — YOLO detection conf below CONFIDENCE_FLOOR
    - incomplete_analysis  — at least one criterion returned UNKNOWN
"""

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
