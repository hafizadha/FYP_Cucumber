"""
Color analysis: assign an A/B/C colour grade from HSV pixel fractions.

════════════════════════════════════════════════════════════════════════
THREE-ZONE CLASSIFICATION  (per-pixel, mutually exclusive)

  Glare   — S ≤ 40 AND V ≥ 150
              Specular highlight; hue is numerically undefined here.
              If glare_pct ≥ GLARE_INVALID_PCT the result is unreliable
              and glare_invalid=True is returned.

  Yellow  — adaptive two-zone gate:
              Core   (H < 20): S ≥ 50  — clearly yellow, faded yellows included.
              Border (H 20–30): S ≥ 100 — must be vivid; rules out pale-green.
              Pixels in the border zone that are low-saturation become Green.

  Green   — all remaining valid (non-glare, non-yellow) pixels.
              Covers pale green, medium green, and dark green without
              needing to sub-classify them.

════════════════════════════════════════════════════════════════════════
GRADING RULES — aligned with UN/ECE FFV-26 cucumber standard:

  Grade A  (Class I — Premium)
    green_pct ≥ 90 %  AND  yellow_pct < 5 %
    Predominantly green, virtually no yellowing.

  Grade C  (Class III — Reject)
    yellow_pct ≥ 20 %
    UN/ECE FFV-26: ≤ 1/5 (20 %) of surface may be discoloured.

  Grade B  (Class II — Standard)
    Everything else  (yellow_pct 5–19 %).

All numeric thresholds are THEORETICAL placeholders.
Calibrate against a labelled ground-truth set before any accuracy claim.
════════════════════════════════════════════════════════════════════════
"""

import cv2
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

# ---------------------------------------------------------------------------
# Glare detection
# ---------------------------------------------------------------------------
GLARE_SAT_MAX = 40  # S ≤ this AND V ≥ GLARE_VAL_MIN → glare pixel
GLARE_VAL_MIN = 150
GLARE_INVALID_PCT = 40.0  # glare_pct ≥ this → colour result unreliable

# ---------------------------------------------------------------------------
# Yellow zone  (adaptive two-zone gate — OpenCV H scale 0-179)
# ---------------------------------------------------------------------------
HUE_YELLOW_CORE = 20  # H < 20  → core yellow  (real ~40°); S gate is relaxed
HUE_YELLOW_MAX = 30  # H 20–30 → borderline;  S gate is strict to rule out pale green
YELLOW_SAT_CORE = 50  # min S for core zone   (faded yellows still count)
YELLOW_SAT_EDGE = 100  # min S for border zone (must be vivid to avoid pale-green FP)

# ---------------------------------------------------------------------------
# Pixel-fraction grading thresholds  — UN/ECE FFV-26 cucumber standard
# ---------------------------------------------------------------------------
GREEN_A_MIN_PCT = 90.0  # Grade A (Class I):   ≥ 90 % surface green
YELLOW_A_MAX_PCT = 5.0  # Grade A:             < 5 % yellow
YELLOW_C_MAX_PCT = 20.0  # Grade C (Class III): ≥ 20 % yellow  (≤ 1/5 surface rule)

# ---------------------------------------------------------------------------
# Visualisation zone colours  (RGB tuples)
# ---------------------------------------------------------------------------
_ZONE_COLORS = {
    "green": (27, 94, 32),  # green  (pale + dark green)
    "yellow": (253, 216, 53),  # yellow (strict: vivid yellow only)
    "glare": (240, 240, 240),  # glare  (specular highlight)
}


# ---------------------------------------------------------------------------
# Core grading function
# ---------------------------------------------------------------------------


def grade_cucumber(crop_bgra: np.ndarray) -> dict:
    """
    HSV pixel-fraction grade for a single cucumber ROI.

    Raises ValueError if glare covers ≥ GLARE_INVALID_PCT of the cucumber
    surface — the caller should treat this as an invalid image and stop.

    Parameters
    ----------
    crop_bgra : ndarray (H, W, 4)
        BGRA image; the alpha channel is the segmentation mask (255 = cucumber,
        0 = background). Background pixels are excluded via the mask so they
        never affect the colour statistics.

    Returns
    -------
    dict
        grade          — "A" | "B" | "C"
        green_pct      — % of non-glare cucumber pixels classified as green
        yellow_pct     — % of non-glare cucumber pixels classified as yellow
        unreliable_pct — % of cucumber pixels that are glare (informational)
    """
    if crop_bgra.ndim != 3 or crop_bgra.shape[2] != 4:
        raise ValueError("grade_cucumber expects a BGRA image (H, W, 4)")

    roi_bgr = crop_bgra[:, :, :3]
    # Alpha channel = segmentation mask; 255 means "this pixel is cucumber".
    # Background pixels still exist in roi_bgr but are excluded below.
    cucumber_px = crop_bgra[:, :, 3] == 255
    total_all = int(cucumber_px.sum())
    if total_all == 0:
        return {"grade": "C", "green_pct": 0.0, "yellow_pct": 0.0, "unreliable_pct": 0.0}

    # Convert to HSV
    # HSV separates colour (Hue) from vividness (Saturation) and brightness
    # (Value), making green vs yellow classification lighting-independent.
    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    H, S, V = cv2.split(hsv)

    # Detect glare and immediately reject if past a threshold.
    # Glare pixels are colourless (low S) and very bright (high V),
    glarePixels     = (S <= GLARE_SAT_MAX) & (V >= GLARE_VAL_MIN)
    nonGlarePixels =  ~glarePixels
    invalidPixelPercent = 100.0 * int(glarePixels.sum()) / total_all
    if invalidPixelPercent >= GLARE_INVALID_PCT:
        raise ValueError(f"Glare too high ({invalidPixelPercent:.2f}%)")

    # Step 3 — Extract H and S for cucumber pixels that are not glare.
    valid_h = H[nonGlarePixels].astype(np.float32)
    valid_s = S[nonGlarePixels].astype(np.float32)

    # Step 4 — Label each pixel as yellow or green using an adaptive rule.
    # Core yellow (H < 20): saturation ≥ 50 — catches faded yellows.
    # Border zone (H 20–30): saturation ≥ 100 — prevents pale-green misclassification.
    # Everything that is not yellow (and not glare) is counted as green.
    total_valid = len(valid_h)
    yellow_mask = ((valid_h < HUE_YELLOW_CORE) & (valid_s >= YELLOW_SAT_CORE)) | (
        (valid_h >= HUE_YELLOW_CORE)
        & (valid_h < HUE_YELLOW_MAX)
        & (valid_s >= YELLOW_SAT_EDGE)
    )
    yellow_pct = 100.0 * float(yellow_mask.sum()) / total_valid
    green_pct = 100.0 - yellow_pct

    # Assign a grade based on the percentage of yellow surface.
    # ≥ 90 % green and < 5 % yellow → Grade A (premium, like Class I in UN/ECE FFV-26).
    # ≥ 20 % yellow → Grade C (reject; exceeds the 1/5 discolouration limit).
    # Everything else → Grade B (acceptable).
    if green_pct >= GREEN_A_MIN_PCT and yellow_pct < YELLOW_A_MAX_PCT:
        grade = "A"
    elif yellow_pct >= YELLOW_C_MAX_PCT:
        grade = "C"
    else:
        grade = "B"

    return {
        "grade":          grade,
        "green_pct":      round(green_pct,      4),
        "yellow_pct":     round(yellow_pct,     4),
        "unreliable_pct": round(unreliable_pct, 4),
    }


# ---------------------------------------------------------------------------
# Diagnostic visualisation — 6-panel step-by-step
# ---------------------------------------------------------------------------


def _hue_zone_overlay(
    rgb: np.ndarray,
    H: np.ndarray,
    mask: np.ndarray,
    S: np.ndarray,
    V: np.ndarray,
    alpha: float = 0.65,
) -> np.ndarray:
    """Return an RGB overlay where each valid pixel is tinted by its hue zone."""
    overlay = rgb.astype(np.float32)
    valid = mask > 0
    unreliable = valid & (S <= GLARE_SAT_MAX) & (V >= GLARE_VAL_MIN)

    yellow = (
        valid
        & ~unreliable
        & (
            ((H < HUE_YELLOW_CORE) & (S >= YELLOW_SAT_CORE))
            | ((H >= HUE_YELLOW_CORE) & (H < HUE_YELLOW_MAX) & (S >= YELLOW_SAT_EDGE))
        )
    )
    zones = [
        ("glare", unreliable),
        ("yellow", yellow),
        ("green", valid & ~unreliable & ~yellow),
    ]
    for key, zmask in zones:
        if zmask.any():
            c = np.array(_ZONE_COLORS[key], dtype=np.float32)
            overlay[zmask] = alpha * c + (1 - alpha) * overlay[zmask]
    return overlay.clip(0, 255).astype(np.uint8)


def plot_color_step_by_step(
    crop_bgra: np.ndarray,
    grade_result: dict,
    save_path=None,
) -> "plt.Figure | None":
    """
    8-panel (3×3) diagnostic for the colour analysis stage.

    Row 1: Masked ROI | Hue-zone overlay | H vs S scatter (adaptive yellow gate)
    Row 2: H channel  | S channel        | V channel
    Row 3: Hue histogram | Grade summary | (empty)
    """
    if crop_bgra.ndim != 3 or crop_bgra.shape[2] != 4:
        raise ValueError("plot_color_step_by_step expects a BGRA image (H, W, 4)")

    roi_bgr = crop_bgra[:, :, :3]
    mask = crop_bgra[:, :, 3]

    hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
    H, S, V = cv2.split(hsv)

    rgb = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2RGB)
    rgb[mask == 0] = 0  # black background for display only

    valid_mask = mask > 0
    glare_px_vis = valid_mask & (S <= GLARE_SAT_MAX) & (V >= GLARE_VAL_MIN)
    non_glare_vis = valid_mask & ~glare_px_vis
    valid_h_vis = H[non_glare_vis].astype(np.float32)
    valid_s_vis = S[non_glare_vis].astype(np.float32)

    H_disp = np.ma.masked_where(~valid_mask, H.astype(np.float32) / 179)
    S_disp = np.ma.masked_where(~valid_mask, S.astype(np.float32))
    V_disp = np.ma.masked_where(~valid_mask, V.astype(np.float32))

    fig, axes = plt.subplots(3, 3, figsize=(18, 14))
    fig.delaxes(axes[2, 2])

    # --- Panel 1: Masked ROI ---
    axes[0, 0].imshow(rgb)
    axes[0, 0].set_title("1. Masked ROI  (background = black)")
    axes[0, 0].axis("off")

    # --- Panel 2: Hue-zone overlay (3 mutually exclusive zones) ---
    overlay = _hue_zone_overlay(rgb, H, mask, S, V)
    axes[0, 1].imshow(overlay)
    legend_patches = [
        Patch(facecolor=np.array(_ZONE_COLORS["green"]) / 255, label="Green"),
        Patch(
            facecolor=np.array(_ZONE_COLORS["yellow"]) / 255,
            label=f"Yellow  (H<{HUE_YELLOW_CORE} S≥{YELLOW_SAT_CORE} / H<{HUE_YELLOW_MAX} S≥{YELLOW_SAT_EDGE})",
        ),
        Patch(facecolor=np.array(_ZONE_COLORS["glare"]) / 255, label="Glare"),
    ]
    axes[0, 1].legend(
        handles=legend_patches, loc="lower right", fontsize=8, framealpha=0.85
    )
    axes[0, 1].set_title("2. Hue-Zone Classification")
    axes[0, 1].axis("off")

    # --- Panel 3: H vs S scatter — visualises the adaptive yellow gate ---
    if len(valid_h_vis) > 0:
        yellow_mask_vis = (
            (valid_h_vis < HUE_YELLOW_CORE) & (valid_s_vis >= YELLOW_SAT_CORE)
        ) | (
            (valid_h_vis >= HUE_YELLOW_CORE)
            & (valid_h_vis < HUE_YELLOW_MAX)
            & (valid_s_vis >= YELLOW_SAT_EDGE)
        )
        pt_colors = np.where(
            yellow_mask_vis[:, np.newaxis],
            np.array(_ZONE_COLORS["yellow"]) / 255,
            np.array(_ZONE_COLORS["green"]) / 255,
        )
        step = max(1, len(valid_h_vis) // 5000)
        axes[0, 2].scatter(
            valid_h_vis[::step],
            valid_s_vis[::step],
            c=pt_colors[::step],
            s=2,
            alpha=0.5,
            linewidths=0,
        )
        axes[0, 2].hlines(
            YELLOW_SAT_CORE,
            0,
            HUE_YELLOW_CORE,
            colors="red",
            linewidths=1.5,
            label=f"Core gate  S≥{YELLOW_SAT_CORE}  (H<{HUE_YELLOW_CORE})",
        )
        axes[0, 2].hlines(
            YELLOW_SAT_EDGE,
            HUE_YELLOW_CORE,
            HUE_YELLOW_MAX,
            colors="darkorange",
            linewidths=1.5,
            label=f"Border gate  S≥{YELLOW_SAT_EDGE}  (H {HUE_YELLOW_CORE}–{HUE_YELLOW_MAX})",
        )
        axes[0, 2].axvline(
            HUE_YELLOW_CORE,
            color="gray",
            linestyle="--",
            linewidth=1,
            label=f"H={HUE_YELLOW_CORE}",
        )
        axes[0, 2].axvline(
            HUE_YELLOW_MAX,
            color="darkgray",
            linestyle="--",
            linewidth=1,
            label=f"H={HUE_YELLOW_MAX}",
        )
        axes[0, 2].set_xlim(0, 60)
        axes[0, 2].set_ylim(0, 255)
        axes[0, 2].set_xlabel("HSV Hue  (OpenCV 0–179, zoomed 0–60)")
        axes[0, 2].set_ylabel("HSV Saturation  (0–255)")
        axes[0, 2].legend(fontsize=7, loc="upper right")
    axes[0, 2].set_title("3. H vs S — Adaptive Yellow Gate")

    # --- Panel 4: Hue channel ---
    # Displayed with the HSV colourmap so each hue value shows its actual colour.
    # Yellow sits near H=0–30, green near H=36–90 (OpenCV 0–179 scale).
    im4 = axes[1, 0].imshow(H_disp, cmap="hsv", vmin=0, vmax=1)
    plt.colorbar(im4, ax=axes[1, 0], fraction=0.046,
                 label="Hue  (0=red → green → back to red at 1)")
    axes[1, 0].set_title("4. Hue  (H)  — colour type")
    axes[1, 0].axis("off")

    # --- Panel 5: Saturation channel ---
    # Bright = vivid colour; dark = grey/white (unreliable hue).
    # Glare pixels are dark here because they are almost colourless.
    im5 = axes[1, 1].imshow(S_disp, cmap="gray", vmin=0, vmax=255)
    plt.colorbar(im5, ax=axes[1, 1], fraction=0.046, label="Saturation  (0–255)")
    axes[1, 1].set_title("5. Saturation  (S)  — colour vividness")
    axes[1, 1].axis("off")

    # --- Panel 6: Value / Brightness channel ---
    # Bright = well-lit; dark = shadow.  Glare pixels are very bright here.
    im6 = axes[1, 2].imshow(V_disp, cmap="gray", vmin=0, vmax=255)
    plt.colorbar(im6, ax=axes[1, 2], fraction=0.046, label="Value  (0–255)")
    axes[1, 2].set_title("6. Value / Brightness  (V)")
    axes[1, 2].axis("off")

    # --- Panel 7: HSV Hue histogram ---
    if len(valid_h_vis) > 0:
        axes[2, 0].hist(valid_h_vis, bins=90, range=(0, 179),
                        color="#37474f", edgecolor="none", linewidth=0)
        axes[2, 0].axvspan(0, HUE_YELLOW_CORE,
                           color=np.array(_ZONE_COLORS["yellow"]) / 255,
                           alpha=0.45, label=f"Core yellow H<{HUE_YELLOW_CORE} S≥{YELLOW_SAT_CORE}")
        axes[2, 0].axvspan(HUE_YELLOW_CORE, HUE_YELLOW_MAX,
                           color=np.array(_ZONE_COLORS["yellow"]) / 255,
                           alpha=0.25,
                           label=f"Border yellow H{HUE_YELLOW_CORE}–{HUE_YELLOW_MAX} S≥{YELLOW_SAT_EDGE}")
        axes[2, 0].axvspan(HUE_YELLOW_MAX, 179,
                           color=np.array(_ZONE_COLORS["green"]) / 255,
                           alpha=0.20, label="Green")
        axes[2, 0].set_xlim(0, 179)
        axes[2, 0].set_xlabel("HSV Hue  (OpenCV 0–179)")
        axes[2, 0].set_ylabel("Valid pixel count")
        axes[2, 0].legend(fontsize=7, loc="upper right")
    axes[2, 0].set_title("7. Hue Distribution")

    # --- Panel 8: Grade summary ---
    metrics = ["green_pct (%)", "yellow_pct (%)"]
    values = [grade_result["green_pct"], grade_result["yellow_pct"]]
    bar_colors = ["#1b5e20", "#f9a825"]
    bars = axes[2, 1].barh(metrics, values, color=bar_colors, edgecolor="black", linewidth=0.5)
    for bar, val in zip(bars, values):
        axes[2, 1].text(
            bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
            f"{val:.2f}%", va="center", fontsize=10,
        )
    axes[2, 1].axvline(GREEN_A_MIN_PCT, color="green", linestyle="--", linewidth=1.0,
                       label=f"Grade-A green min  {GREEN_A_MIN_PCT:.0f}%")
    axes[2, 1].axvline(YELLOW_A_MAX_PCT, color="blue", linestyle=":", linewidth=1.0,
                       label=f"Grade-A yellow max  {YELLOW_A_MAX_PCT:.0f}%")
    axes[2, 1].axvline(YELLOW_C_MAX_PCT, color="red", linestyle=":", linewidth=1.0,
                       label=f"Grade-C yellow trigger  {YELLOW_C_MAX_PCT:.0f}%")
    axes[2, 1].set_xlim(0, 105)
    axes[2, 1].set_xlabel("Surface fraction (%)")
    axes[2, 1].legend(fontsize=7)
    axes[2, 1].set_title(
        f"8. Result: Grade {grade_result['grade']}  "
        f"green={grade_result['green_pct']:.2f}%  yellow={grade_result['yellow_pct']:.2f}%",
        fontweight="bold",
    )
    axes[2, 1].grid(axis="x", alpha=0.3)

    fig.suptitle(
        f"Colour Analysis — Grade {grade_result['grade']}  |  "
        f"green={grade_result['green_pct']:.2f}%  "
        f"yellow={grade_result['yellow_pct']:.2f}%",
        fontsize=13, fontweight="bold",
    )
    fig.tight_layout()

    if save_path is not None:
        fig.savefig(save_path, dpi=120, bbox_inches="tight")
        plt.close(fig)
        return None
    return fig


# ---------------------------------------------------------------------------
# Single-panel summary for the dashboard
# ---------------------------------------------------------------------------


def plot_color_summary(crop_bgra: np.ndarray, result: dict) -> plt.Figure:
    """Single-panel hue-zone overlay for the Streamlit dashboard tile."""
    if crop_bgra.ndim != 3 or crop_bgra.shape[2] != 4:
        raise ValueError("plot_color_summary expects a BGRA image (H, W, 4)")

    roi_bgr = crop_bgra[:, :, :3]
    mask = crop_bgra[:, :, 3]
    rgb = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2RGB)
    rgb[mask == 0] = 0  # black background for display only

    fig, ax = plt.subplots(figsize=(2.6, 2.6))
    if (mask > 0).any():
        hsv = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2HSV)
        H, S, V = cv2.split(hsv)
        overlay = _hue_zone_overlay(rgb, H, mask, S, V, alpha=0.6)
        ax.imshow(overlay)
    else:
        ax.imshow(rgb)

    ax.axis("off")
    fig.tight_layout(pad=0.2)
    return fig


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    from pathlib import Path

    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/rois")
    paths = sorted(target.glob("*.png")) if target.is_dir() else [target]
    for p in paths:
        img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if img is None or img.shape[-1] != 4:
            print(f"{p.name}: skipped (need BGRA)")
            continue
        grd = grade_cucumber(img)
        print(
            f"{p.name}: grade={grd['grade']}  "
            f"green={grd['green_pct']:7.4f}%  "
            f"yellow={grd['yellow_pct']:7.4f}%  "
            f"glare={grd['unreliable_pct']:7.4f}%"
        )
        fig = plot_color_step_by_step(img, grd)
        plt.show()
        plt.close(fig)
