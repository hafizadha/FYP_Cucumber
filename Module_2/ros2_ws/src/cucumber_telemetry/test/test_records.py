"""Unit tests for the ROS-free dashboard record assembly."""
from cucumber_telemetry import records as r


def test_safe_number_sanitises_nan_inf_and_none():
    assert r.safe_number(float("nan")) == 0.0
    assert r.safe_number(float("inf")) == 0.0
    assert r.safe_number(None) == 0.0
    assert r.safe_number("bad", default=-1.0) == -1.0
    assert r.safe_number(3) == 3.0


def test_straightness_from_ratio_is_clamped_complement():
    assert r.straightness_from_ratio(0.25) == 0.75
    assert r.straightness_from_ratio(-1.0) == 1.0
    assert r.straightness_from_ratio(5.0) == 0.0


def test_iso_from_stamp_uses_stamp_and_falls_back_to_now():
    iso = r.iso_from_stamp(0, 0, now=0.0)
    assert iso.startswith("1970-01-01")
    stamped = r.iso_from_stamp(1_600_000_000, 0)
    assert stamped.startswith("2020-09-13")


def test_build_record_shape_and_sanitisation():
    rec = r.build_record(
        record_id="cuke_0001",
        timestamp="2026-01-01T00:00:00Z",
        grade="a",
        confidence=float("nan"),
        flags=["low_confidence", "low_confidence", "no_grasp"],
        curvature={"ratio": 0.1, "category": "SLIGHTLY_CROOKED", "spine_length_px": 321.5},
        colour={"grade": "B", "green_pct": 92.0, "yellow_pct": 8.0, "glare_pct": 1.0},
        defects={"category": "NONE", "rot_pct": 0.0, "scar_pct": 0.5},
        pick={"x": 0.3, "y": 0.1, "z": 0.08, "angle_rad": 0.2},
        arm_status="GRADING",
        images={"roi": "http://robot:8000/media/roi.png"},
    )
    assert rec["id"] == "cuke_0001"
    assert rec["grade"] == "A"  # upper-cased
    assert rec["confidence"] == 0.0  # NaN sanitised
    assert rec["flags"] == ["low_confidence", "no_grasp"]  # deduped, order kept
    assert rec["curvature"]["spineLengthPx"] == 321.5
    assert rec["curvature"]["straightness"] == 0.9
    assert rec["colour"]["yellowPct"] == 8.0
    assert rec["pick"]["angleRad"] == 0.2
    assert rec["armStatus"] == "GRADING"
    assert rec["images"]["roi"].endswith("roi.png")
    # JSON-serialisable (no NaN token).
    import json

    json.dumps(rec, allow_nan=False)


def test_build_record_defaults_when_subs_missing():
    rec = r.build_record(
        record_id="cuke_0002",
        timestamp="2026-01-01T00:00:00Z",
        grade="C",
        confidence=0.9,
        flags=None,
    )
    assert rec["flags"] == []
    assert rec["curvature"]["category"] == "UNKNOWN"
    assert rec["colour"]["grade"] == "UNKNOWN"
    assert "pick" not in rec
