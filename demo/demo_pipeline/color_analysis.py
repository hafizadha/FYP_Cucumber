"""Grade cucumber colour using HSV and Lab values.

Ignore glare, find yellow pixels inside the cucumber mask, and use the
yellow percentage to assign A, B, or C."""
from __future__ import annotations

import cv2
import numpy as np

from .config import Config, load_config

_DEFAULT_CFG = load_config()


def classify(hsv: np.ndarray, lab: np.ndarray, cfg: Config) -> tuple[np.ndarray, np.ndarray]:

    color_settings = cfg.color
    h, s, v = cv2.split(hsv)
    # OpenCV stores Lab b* with an offset of 128.
    b = cv2.extractChannel(lab, 2).astype(np.int16) - 128

    # Glare zone has low saturation and high value.
    glare = (s <= color_settings.glare_sat_max) & (v >= color_settings.glare_val_min)

    # Yellow zone is two-part: core and border.
    core_yellow = (
        (h >= color_settings.yellow_h_min)
        & (h < color_settings.yellow_core_h_max)
        & (s >= color_settings.yellow_core_s_min)
    )
    border_yellow = (
        (h >= color_settings.yellow_core_h_max)
        & (h < color_settings.yellow_border_h_max)
        & (s >= color_settings.yellow_border_s_min)
    )
    yellow = (core_yellow | border_yellow) & (b > color_settings.yellow_b_min)

    return glare, yellow


def _surface_zones(roi_bgra: np.ndarray, cfg: Config):
    if roi_bgra.ndim != 3 or roi_bgra.shape[2] != 4:
        raise ValueError("Expected a BGRA image (alpha channel = cucumber mask)")

    bgr = roi_bgra[:, :, :3]
    mask = roi_bgra[:, :, 3] > 0

    if cfg.color.edge_erode > 0:
        erode_pixels = cfg.color.edge_erode
        kernel = np.ones((2 * erode_pixels + 1, 2 * erode_pixels + 1), dtype=np.uint8)
        mask = cv2.erode(mask.astype(np.uint8), kernel).astype(bool)

    # Convert to HSV and Lab for zone classification
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab)
    glare, yellow = classify(hsv, lab, cfg)

    return mask, glare & mask, yellow & mask & ~glare


def grade_cucumber(roi_bgra: np.ndarray, cfg: Config = _DEFAULT_CFG) -> dict:
    """Grade a cucumber crop by surface colour.

    Args:
        roi_bgra: BGRA crop; the alpha channel is the cucumber mask
            (255 = cucumber, 0 = background).

    Returns:
        dict with keys ``grade`` ("A"/"B"/"C"), ``green_pct``, ``yellow_pct``,
        and ``glare_pct`` (invalid). ``green + yellow`` sum to 100 over the
        analysable surface.

    Raises:
        ValueError: if the mask is empty or the glare fraction exceeds the
            rejection threshold (colour analysis unreliable).
    """
    mask, glare, yellow = _surface_zones(roi_bgra, cfg)
    total = int(mask.sum())
    if total == 0:
        raise ValueError("Empty cucumber mask")

    yellow_pixels = int((yellow & mask).sum())
    glare_pixels = int((glare & mask).sum())

    glare_pct = glare_pixels / total * 100.0
    analysable = total - glare_pixels

    if analysable > 0:
        yellow_pct = yellow_pixels / analysable * 100.0
        green_pct = (analysable - yellow_pixels) / analysable * 100.0
    else:
        yellow_pct = green_pct = 0.0

    if glare_pct > cfg.color.glare_reject_pct:
        raise ValueError(
            f"Excessive glare ({glare_pct:.1f}% > "
            f"{cfg.color.glare_reject_pct:.0f}%); colour analysis unreliable"
        )

    if yellow_pct < cfg.color.grade_a_yellow_pct:
        grade = "A"
    elif yellow_pct < cfg.color.grade_b_yellow_pct:
        grade = "B"
    else:
        grade = "C"

    return {
        "grade": grade,
        "green_pct": round(green_pct, 3),
        "yellow_pct": round(yellow_pct, 3),
        "glare_pct": round(glare_pct, 3),
    }


def color_zone_overlay_bgr(roi_bgra: np.ndarray, cfg: Config = _DEFAULT_CFG) -> np.ndarray:
    """Show green, yellow and glare zones in the original cucumber mask."""
    mask, glare, yellow = _surface_zones(roi_bgra, cfg)
    overlay = np.zeros((*mask.shape, 3), dtype=np.uint8)
    overlay[mask & ~yellow & ~glare] = (0, 200, 0)
    overlay[mask & yellow] = (0, 220, 255)
    overlay[mask & glare] = (180, 180, 180)
    return overlay
