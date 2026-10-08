"""Colour analysis — HSV two-zone gating with CIELAB confirmation.

Implements the design in ``docs/Viva_Defense/04_HSV_Color_Analysis.md``.

Every non-background pixel inside the cucumber mask is classified into one of
three mutually exclusive zones (priority-ordered):

* **glare** (specular highlight): ``S <= 40`` AND ``V >= 150`` — excluded from
  the colour percentages.
* **yellow**: core ``H in [yellow_h_min, 20) & S >= 50``, or border
  ``H in [20, 30) & S >= 100``; both additionally require ``b* > yellow_b_min``
  (yellow opponent confirmation).
* **green**: everything else.

The yellow fraction drives the A/B/C colour grade.
"""
from __future__ import annotations

import cv2
import numpy as np

from config import Config, load_config

_DEFAULT_CFG = load_config()


def _classify(
    hsv: np.ndarray, lab: np.ndarray, cfg: Config
) -> tuple[np.ndarray, np.ndarray]:
    """Return ``(glare, yellow)`` boolean masks from HSV/Lab images.

    ``lab`` is an OpenCV ``cv2.COLOR_*2Lab`` image; the ``b`` channel is centred
    by subtracting 128 so neutral is 0.
    """
    c = cfg.color
    h, s, v = cv2.split(hsv)
    _, _, b = cv2.split(lab)
    b = b.astype(np.int16) - 128

    glare = (s <= c.glare_sat_max) & (v >= c.glare_val_min)

    core_yellow = (
        (h >= c.yellow_h_min)
        & (h < c.yellow_core_h_max)
        & (s >= c.yellow_core_s_min)
        & (b > c.yellow_b_min)
    )
    border_yellow = (
        (h >= c.yellow_core_h_max)
        & (h < c.yellow_border_h_max)
        & (s >= c.yellow_border_s_min)
        & (b > c.yellow_b_min)
    )
    yellow = core_yellow | border_yellow

    return glare, yellow


def apply_white_balance(bgr: np.ndarray, cfg: Config = _DEFAULT_CFG) -> np.ndarray:
    """Apply the configured software white-balance gains to a BGR image.

    Multiplicative per-channel gains (green-normalised) correct for illuminant
    colour before HSV/Lab conversion. A no-op when ``color.white_balance.enabled``
    is false. The shared Orbbec driver's auto-white-balance is never touched.
    """
    wb = cfg.color.white_balance
    if not wb.enabled:
        return bgr
    gains = np.array([wb.g_b, wb.g_g, wb.g_r], dtype=np.float32)
    return np.clip(bgr.astype(np.float32) * gains, 0, 255).astype(np.uint8)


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
    if roi_bgra.ndim != 3 or roi_bgra.shape[2] != 4:
        raise ValueError("Expected a BGRA image (alpha channel = cucumber mask)")

    bgr = roi_bgra[:, :, :3]
    mask = roi_bgra[:, :, 3] > 0
    bgr = apply_white_balance(bgr, cfg)

    if cfg.color.edge_erode > 0:
        k = cfg.color.edge_erode
        kernel = np.ones((2 * k + 1, 2 * k + 1), dtype=np.uint8)
        mask = cv2.erode(mask.astype(np.uint8), kernel).astype(bool)

    total = int(mask.sum())
    if total == 0:
        raise ValueError("Empty cucumber mask")

    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab)
    glare, yellow = _classify(hsv, lab, cfg)

    n_glare = int((glare & mask).sum())
    n_yellow = int((yellow & mask).sum())

    glare_pct = n_glare / total * 100.0
    analysable = total - n_glare

    if analysable > 0:
        yellow_pct = n_yellow / analysable * 100.0
        green_pct = (analysable - n_yellow) / analysable * 100.0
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


def _hue_zone_overlay(
    rgb: np.ndarray,
    L: np.ndarray,
    mask: np.ndarray,
    A: np.ndarray,
    B: np.ndarray,
    cfg: Config = _DEFAULT_CFG,
) -> np.ndarray:
    """Render an RGB overlay colour-coding each pixel's zone.

    ``L``/``A``/``B`` are the CIELAB channels (uint8); only ``B`` (b*) is used
    for the yellow confirmation. The hue gating itself uses HSV (see
    :func:`grade_cucumber`).
    """
    mask = np.asarray(mask, dtype=bool)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lab = cv2.merge([L, A, B])
    glare, yellow = _classify(hsv, lab, cfg)

    overlay = np.zeros_like(rgb, dtype=np.uint8)
    overlay[mask & ~yellow & ~glare] = (0, 200, 0)  # green
    overlay[mask & yellow] = (255, 220, 0)          # yellow
    overlay[mask & glare] = (180, 180, 180)         # glare -> grey

    return overlay


def color_zone_overlay_bgr(roi_bgra: np.ndarray, cfg: Config = _DEFAULT_CFG) -> np.ndarray:
    """Return a BGR overlay image colour-coding each pixel's zone.

    Background (alpha == 0) is black. Intended for saving inspection images.
    """
    bgr = roi_bgra[:, :, :3]
    mask = roi_bgra[:, :, 3] > 0
    bgr = apply_white_balance(bgr, cfg)
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2Lab)
    L, A, B = cv2.split(lab)
    overlay_rgb = _hue_zone_overlay(rgb, L, mask, A, B, cfg)
    return cv2.cvtColor(overlay_rgb, cv2.COLOR_RGB2BGR)
