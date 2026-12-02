"""Unit tests for the Module_1/config.yaml <-> ThresholdSettings mapping."""
from cucumber_telemetry import thresholds as t

SAMPLE = """\
# Module 1 config (sample)
paths:
  weights:
    cucumber_seg: models/cuke_seg.pt

inference:
  imgsz: 1024
  conf: 0.8          # detection confidence
  iou: 0.7
  retina_masks: true

curvature:
  straight_threshold: 0.05
  crooked_threshold: 0.2   # crooked line
  smooth_window: 9

color:
  glare_sat_max: 40
  glare_val_min: 150
  yellow_h_min: 12
  yellow_core_h_max: 20
  yellow_core_s_min: 50
  yellow_border_h_max: 30
  yellow_border_s_min: 100
  yellow_b_min: 15
  edge_erode: 1
  grade_a_yellow_pct: 5.0
  grade_b_yellow_pct: 20.0
  glare_reject_pct: 40.0

defects:
  imgsz: 1024
  conf: 0.25
  iou: 0.7
  rot_severe_pct: 3.0
  scar_major_pct: 10.0
  scar_severe_pct: 33.0

grading:
  confidence_floor: 0.5
"""


def _write(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text(SAMPLE, encoding="utf-8")
    return p


def test_load_maps_sections_to_settings(tmp_path):
    p = _write(tmp_path)
    s = t.load_thresholds(p)
    assert s["inference"]["conf"] == 0.8
    assert s["inference"]["retinaMasks"] is True
    assert s["curvature"]["crookedThreshold"] == 0.2
    assert "straightThreshold" not in s["curvature"]
    assert s["colour"]["glareRejectPct"] == 40.0
    assert s["colour"]["yellowHMin"] == 12
    assert s["defects"]["scarSeverePct"] == 33.0
    assert s["grading"]["confidenceFloor"] == 0.5


def test_load_missing_file_returns_defaults(tmp_path):
    s = t.load_thresholds(tmp_path / "nope.yaml")
    assert s == t.DEFAULT_SETTINGS


def test_save_roundtrip_preserves_comments(tmp_path):
    p = _write(tmp_path)
    s = t.load_thresholds(p)
    s["inference"]["conf"] = 0.6
    s["curvature"]["crookedThreshold"] = 0.35
    s["colour"]["gradeAYellowPct"] = 4.0
    s["grading"]["confidenceFloor"] = 0.7
    t.save_thresholds(p, s, backup=False)

    text = p.read_text(encoding="utf-8")
    # comments survive
    assert "# detection confidence" in text
    assert "# crooked line" in text
    assert "# Module 1 config (sample)" in text
    # values updated
    reloaded = t.load_thresholds(p)
    assert reloaded["inference"]["conf"] == 0.6
    assert reloaded["curvature"]["crookedThreshold"] == 0.35
    assert reloaded["colour"]["gradeAYellowPct"] == 4.0
    assert reloaded["grading"]["confidenceFloor"] == 0.7
    # untouched nested value intact
    assert "cucumber_seg: models/cuke_seg.pt" in text


def test_render_does_not_touch_other_sections(tmp_path):
    p = _write(tmp_path)
    out = t.render_config(SAMPLE, t.DEFAULT_SETTINGS)
    assert "cucumber_seg: models/cuke_seg.pt" in out
    assert "imgsz: 1024" in out
