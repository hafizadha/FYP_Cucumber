from __future__ import annotations

DEFAULT_THRESHOLDS = {
    "inference": {"imgsz": 1024, "conf": 0.8, "iou": 0.7, "retinaMasks": True},
    "curvature": {
        "crookedThreshold": 0.2,
        "smoothWindow": 9,
    },
    "colour": {
        "glareSatMax": 40,
        "glareValMin": 150,
        "yellowHMin": 12,
        "yellowCoreHMax": 40,
        "yellowCoreSMin": 50,
        "yellowBorderHMax": 55,
        "yellowBorderSMin": 100,
        "yellowBMin": 20,
        "edgeErode": 1,
        "gradeAYellowPct": 5.0,
        "gradeBYellowPct": 33.0,
        "glareRejectPct": 40.0,
    },
    "defects": {
        "imgsz": 1024,
        "conf": 0.25,
        "iou": 0.7,
        "rotGradeAPct": 5.0,
        "rotSeverePct": 10.0,
        "scarMajorPct": 5.0,
        "scarSeverePct": 33.0,
    },
    "grading": {"confidenceFloor": 0.5},
}
