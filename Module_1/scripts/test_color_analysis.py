"""Synthetic colour-zone tests for ``color_analysis.grade_cucumber``.

Each test builds a BGRA crop (alpha = cucumber mask) from known colours and
asserts the zone accounting behaves as expected. Runnable standalone::

    python test_color_analysis.py

Colour -> zone mapping (verified against OpenCV BGR2HSV/BGR2Lab):
    green  BGR(0,160,0)     H=60 -> green
    yellow BGR(0,180,210)   H=26 -> yellow (border zone)
    red    BGR(0,0,180)     H=0  -> green (hue is not yellow)
    orange BGR(0,120,240)   H=15 -> yellow (core zone)
    glare  BGR(230,230,230) S=0 V=230 -> glare (invalid)
    shadow BGR(15,15,15)    V=15 -> green (not glare, not yellow)
"""
from __future__ import annotations

import numpy as np

from color_analysis import grade_cucumber

GREEN = (0, 160, 0)
YELLOW = (0, 180, 210)
RED = (0, 0, 180)
ORANGE = (0, 120, 240)
GLARE = (230, 230, 230)
SHADOW = (15, 15, 15)


def _bgra(bands: list[tuple[tuple[int, int, int], int]], width: int = 40) -> np.ndarray:
    """Build a BGRA crop from ``(bgr, rows)`` bands; alpha = 255 everywhere."""
    height = sum(rows for _, rows in bands)
    img = np.zeros((height, width, 4), dtype=np.uint8)
    img[:, :, 3] = 255
    y = 0
    for bgr, rows in bands:
        img[y : y + rows, :, :3] = bgr
        y += rows
    return img


def _close(a: float, b: float, tol: float = 6.0) -> bool:
    return abs(a - b) <= tol


def test_full_green() -> None:
    r = grade_cucumber(_bgra([(GREEN, 100)]))
    assert r["grade"] == "A", r
    assert r["yellow_pct"] < 1.0, r
    assert r["green_pct"] > 90.0, r


def test_full_yellow() -> None:
    r = grade_cucumber(_bgra([(YELLOW, 100)]))
    assert r["grade"] == "C", r
    assert r["yellow_pct"] > 90.0, r


def test_red_is_not_yellow() -> None:
    # Red hue (H=0) is outside the yellow band -> green.
    r = grade_cucumber(_bgra([(RED, 100)]))
    assert r["green_pct"] > 90.0, r
    assert r["yellow_pct"] < 5.0, r


def test_orange_counts_as_yellow() -> None:
    # Orange (H=15) sits inside the core-yellow hue band and passes the b*
    # confirmation, so it is counted as yellowing.
    r = grade_cucumber(_bgra([(ORANGE, 100)]))
    assert r["yellow_pct"] > 90.0, r


def test_shadow_is_green() -> None:
    # Dark pixels (V=15) are not glare and not yellow -> green.
    r = grade_cucumber(_bgra([(SHADOW, 30), (GREEN, 70)]))
    assert r["green_pct"] > 90.0, r
    assert r["glare_pct"] < 1.0, r


def test_glare_rejects() -> None:
    try:
        grade_cucumber(_bgra([(GLARE, 100)]))
    except ValueError as e:
        assert "glare" in str(e)
    else:
        raise AssertionError("expected ValueError on full-glare image")


def test_combined_band_accounting() -> None:
    # green, yellow, glare, green  (equal 30px bands)
    r = grade_cucumber(_bgra([
        (GREEN, 30), (YELLOW, 30), (GLARE, 30), (GREEN, 30),
    ]))
    # analysable = green*2 + yellow = 3 bands; invalid = glare = 1 band.
    assert _close(r["yellow_pct"], 33.3), r
    assert _close(r["green_pct"], 66.7), r
    assert _close(r["glare_pct"], 25.0), r


def test_empty_mask_rejects() -> None:
    img = np.zeros((20, 20, 4), dtype=np.uint8)
    try:
        grade_cucumber(img)
    except ValueError as e:
        assert "mask" in str(e)
    else:
        raise AssertionError("expected ValueError on empty mask")


def test_white_balance_neutralises_card() -> None:
    import dataclasses

    from color_analysis import apply_white_balance
    from config import load_config, WhiteBalance

    cfg = load_config()
    tinted = np.full((20, 20, 3), (100, 128, 156), dtype=np.uint8)  # warm cast
    wb = WhiteBalance(enabled=True, g_b=128 / 100, g_g=1.0, g_r=128 / 156)
    cfg_wb = dataclasses.replace(cfg, color=dataclasses.replace(cfg.color, white_balance=wb))
    out = apply_white_balance(tinted, cfg_wb)
    means = out.reshape(-1, 3).mean(axis=0)
    for v in means:
        assert abs(v - 128) < 3, means


def test_white_balance_disabled_is_noop() -> None:
    import dataclasses

    from color_analysis import apply_white_balance
    from config import load_config

    cfg = load_config()
    tinted = np.full((5, 5, 3), (10, 20, 30), dtype=np.uint8)
    out = apply_white_balance(tinted, cfg)
    assert np.array_equal(out, tinted)


def main() -> None:
    tests = [
        test_full_green, test_full_yellow, test_red_is_not_yellow,
        test_orange_counts_as_yellow, test_shadow_is_green,
        test_glare_rejects, test_combined_band_accounting, test_empty_mask_rejects,
        test_white_balance_neutralises_card, test_white_balance_disabled_is_noop,
    ]
    for t in tests:
        t()
        print(f"ok - {t.__name__}")
    print(f"\n{len(tests)} tests passed.")


if __name__ == "__main__":
    main()
