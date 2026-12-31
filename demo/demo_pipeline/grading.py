from .config import load_config

CFG = load_config()

CONFIDENCE_FLOOR = CFG.grading.confidence_floor


def assign_grade(
    curvature_cat: str,
    color_grade: str,
    defects_cat: str,
    confidence: float,
) -> tuple[str, list[str]]:
    """Reject on any C criterion. Award A only when all three criteria pass."""
    flags: list[str] = []
    if confidence < CONFIDENCE_FLOOR:
        flags.append("low_confidence")

    if "UNKNOWN" in (curvature_cat, color_grade, defects_cat):
        flags.append("incomplete_analysis")

    if (
        curvature_cat == "CROOKED"
        or color_grade == "C"
        or defects_cat == "SEVERE"
    ):
        return "C", flags

    if (
        curvature_cat == "STRAIGHT"
        and color_grade == "A"
        and defects_cat == "NONE"
    ):
        return "A", flags

    return "B", flags
