"""
    1. If any criterion is at its WORST level (CROOKED, PALE, or SEVERE),
       the cucumber is automatically downgraded to C.
    2. If all three criteria are at their BEST levels simultaneously
       (STRAIGHT, GREEN/DARK_GREEN, NONE defects), the grade is A.
    3. Anything else lands in B.

Includes flags for certain cases:
    - low_confidence       — YOLO detection conf below CONFIDENCE_FLOOR
    - incomplete_analysis  — at least one criterion returned UNKNOWN;
"""

CONFIDENCE_FLOOR = 0.5

CURVATURE_BEST = {"STRAIGHT"}
CURVATURE_WORST = {"CROOKED"}

DEFECTS_BEST = {"NONE"}
DEFECTS_WORST = {"SEVERE"}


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
        return "C", flags

    if (
        curvature_cat in CURVATURE_WORST
        or color_grade == "C"
        or defects_cat in DEFECTS_WORST
    ):
        return "C", flags

    if (
        curvature_cat in CURVATURE_BEST
        and color_grade == "A"
        and defects_cat in DEFECTS_BEST
    ):
        return "A", flags

    return "B", flags
