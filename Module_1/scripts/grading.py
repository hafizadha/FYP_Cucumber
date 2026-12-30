from config import load_config

CFG = load_config()

CONFIDENCE_FLOOR = CFG.grading.confidence_floor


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

    if color_grade == "C" or defects_cat == "C":
        return "C", flags
    if curvature_cat == "STRAIGHT" and color_grade == "A" and defects_cat == "A":
        return "A", flags
    return "B", flags
