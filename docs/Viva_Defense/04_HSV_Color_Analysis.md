# Colour Analysis — HSV Two-Zone Gating with CIELAB Confirmation

---

## How It Works

Colour analysis determines cucumber ripeness by measuring the proportion of the surface that is green versus yellow. A fully green cucumber is premium; significant yellowing indicates over-ripeness and a lower grade.

### Why HSV (with CIELAB confirmation), not RGB or CIELAB alone?

| Colour Space | Hue/Chroma Separation | Lighting Robustness | Role in this module |
|---|---|---|---|
| **RGB** | None — R, G, B all mix brightness and colour | Poor | None (never used) |
| **HSV** | Hue (colour) separated from Value (brightness) | Good | Primary: hue gates green vs yellow |
| **CIELAB** | Perceptually uniform; `a*` (green↔red) and `b*` (blue↔yellow) are opponent axes | Excellent | Confirmation: `a*` rejects red/rot, `b*` confirms yellow |

**HSV is the primary gate** because it separates the Hue channel (which discriminates green vs yellow) from the Value channel (brightness), making the classifier robust to shadows and specular highlights.

**CIELAB is used as a confirmation channel**, not the primary gate, for two specific jobs hue alone handles poorly:

1. **`a*` rejects red/rot from yellow.** Ripening yellow and rot/bruise discolouration both sit at low hue (orange-red ≈ H 0–15). Hue gating alone cannot tell "ripe yellow" from "red rot." The `a*` opponent axis does: yellow has `a*` near zero, rot/bruise tissue has strongly positive `a*`. Pixels with `a* ≥ 20` are routed to a red/rot zone and never counted as yellow.
2. **`b*` confirms yellow.** Saturated yellow has strongly positive `b*` (the yellow-blue axis). Requiring `b* > 5` rejects achromatic residue that passes the hue/saturation gates by accident.

This is consistent with Nuraini et al. (2023), who needed CIELAB *and* HSV *and* a learned classifier for six tomato stages only 10–20° apart. This problem is two classes ~40 hue units apart, so a deterministic HSV gate suffices — with CIELAB kept only for the one boundary (yellow vs red) where hue is genuinely ambiguous.

### Five-Zone Pixel Classification

Every non-background pixel inside the cucumber mask is classified into one of five **mutually exclusive, priority-ordered** zones:

**Zone 1 — Glare (specular highlight)**
```
Saturation ≤ 40 AND Value ≥ 150
```
Specular highlights wash out hue — a reflective green surface appears white/grey. These pixels are excluded from the colour percentages.

**Zone 2 — Shadow (underexposed)**
```
Value < 45
```
The mirror of glare: dark pixels have unreliable hue, and the old "green = everything else" rule silently counted shadow pixels as green, inflating `green_pct`. Shadow is now excluded symmetrically to glare.

**Zone 3 — Red / rot (defect tissue)**
```
Lab a* ≥ 20
```
Strongly red tissue is rot/bruise, not ripeness yellow. Excluded from both green and yellow, and reported as `other_pct`. The defect module owns the actual rot decision; this zone only prevents rot from inflating `yellow_pct`.

**Zone 4 — Yellow (adaptive two-zone gating)**
```
Core yellow   (12 ≤ H < 20): S ≥ 50  AND b* > 5 AND a* < 20
Border yellow (20 ≤ H < 30): S ≥ 100 AND b* > 5 AND a* < 20
```
A single fixed saturation threshold would either include pale greens (too loose) or exclude faded yellows (too strict). The two-zone gate applies different saturation thresholds in the core and border hue bands. The lower hue bound (`H ≥ 12`) excludes orange-red (H 0–11) from the yellow band.

**Zone 5 — Green**
All remaining pixels (not glare, not shadow, not red, not yellow).

### A/B/C Grading Narration — Colour Criterion

```
analysable   = total_mask_pixels − glare_pixels − shadow_pixels
yellow_pct   = yellow_pixels / analysable
green_pct    = green_pixels / analysable
other_pct    = red_pixels  / analysable        (green + yellow + other = 100%)
```

**Glare/Shadow Guard:** if `(glare + shadow)` exceeds 40% of the surface, the image is rejected as unreliable.

**Grade A (ColourGrade A — Class I eligible):** `yellow_pct < 5%`
**Grade B (ColourGrade B — Class II ceiling):** `5% ≤ yellow_pct < 20%`
**Grade C (ColourGrade C — hard veto):** `yellow_pct ≥ 20%`

**Why 5% and 20%, not the standard's numbers?**
UN/ECE FFV-15 (cucumbers) states Class I tolerates only a *"slight defect in colouring"* and Class II tolerates *"defects in colouring up to one-third (33%) of the surface."* The standard gives no numeric Class I percentage — "slight" is qualitative. The pipeline operationalises this:
- Grade A `< 5%` is a concrete, conservative reading of "slight" — stricter than any grader would call "one-third."
- Grade B `< 20%` is deliberately stricter than Class II's 33% ceiling.

The conservative bias is intentional for two reasons:

1. **Food-safety direction.** False rejection (calling a Grade A cucumber Grade B) is economically wasteful but food-safe. False acceptance (passing an over-ripe cucumber as Grade B) is the dangerous failure mode. Conservative thresholds bias toward rejection.
2. **FYP 2 calibration will move them.** These are theoretical starting points. Empirical calibration against human-graded samples (FYP 2) will move the thresholds toward the standard's values if the data supports it.

> **Note:** All grade thresholds are theoretical placeholders. Empirical calibration against human-graded samples is a FYP 2 task (see `FYP2_Next_Steps.md`, Priority 2).

---

## Justification

**1. Hue separation from brightness is essential for robustness.**
Market sorting environments have overhead lighting, shadows from adjacent cucumbers, and surface sheen. RGB classifiers fail because the same green surface produces wildly different (R,G,B) values under bright vs dim lighting. HSV's Hue channel is largely invariant to this, and the Value channel is used explicitly to *remove* the unreliable brightness extremes (glare and shadow) rather than let them corrupt the colour ratio.

**2. Adaptive gating handles the green-yellow boundary.**
The green→yellow transition in ripening cucumbers is gradual. A single hue threshold would misclassify lime-green (pale, desaturated) as yellow. The two-zone gate applies different saturation thresholds in the core-yellow and border hue bands, matching human perception.

**3. Opponent-axis confirmation resolves the yellow/red ambiguity hue cannot.**
The `a*` guard is the load-bearing fix: without it, rot and bruise discolouration (orange-red, H 0–15) would be counted as yellow, inflating `yellow_pct` and corrupting the grade. This is the one boundary where HSV hue is genuinely ambiguous and CIELAB earns its inclusion.

**4. Symmetric unreliable-pixel handling.**
Glare (bright, desaturated) and shadow (dark) are both excluded. Treating only glare as unreliable — the original design — silently counted shadows as green. The symmetric treatment makes `green_pct` honest.

**5. Direct operationalisation of the international standard.**
UN/ECE FFV-15 defines colour grades as a percentage of surface discoloration ("up to one-third"). Pixel counting directly measures this percentage. The method is semantically aligned with the standard's own measurement concept.

**6. Peer-reviewed literature validates HSV + CIELAB for produce colour.**
Nuraini et al. (2023) used CIELAB + HSV + LDA for six tomato stages (88.19% accuracy). They needed *both* colour spaces because adjacent stages differ by only 10–20° of hue. This module uses HSV for the large green/yellow gap and CIELAB's opponent axes only for the yellow/red boundary — exactly where each space is needed.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Why not CIELAB? It's the international standard colour space for food colour measurement."

**Who asks this:** Dr. Woo Chaw Seng.

> *"Food colour standards use CIELAB because it's perceptually uniform. HSV is an engineering approximation. Shouldn't a standards-aligned grader use CIELAB?"*

**Defense:**

CIELAB's perceptual uniformity matters when colour distances are small and when a single scalar "closeness" is required. Nuraini et al. (2023) needed CIELAB *and* HSV specifically to separate adjacent tomato stages under 10° apart. My primary separation — green vs yellow — is ~40 OpenCV hue units apart (roughly 80°); HSV alone resolves it. CIELAB is not discarded, though: the `a*` and `b*` opponent axes are used for the two places hue fails (red/rot rejection and yellow confirmation). Full CIELAB with per-camera white-point calibration is unnecessary for a two-class problem and impractical without a calibrated colorimeter in a student lab. The hybrid is the calibrated position: HSV where hue is discriminative, CIELAB where hue is ambiguous.

---

### Attack 2 — "Your thresholds look arbitrary — H<20, S≥50, a*≥20, etc. How were they derived? And your grade thresholds (5%, 20%) don't match the standard (33%)."

**Who asks this:** Dr. Woo Chaw Seng — his sharpest methodological attack.

> *"You have six HSV parameters, two Lab parameters and two grade thresholds. None match the standard's exact numbers, and none appear empirically derived. These are guesses."*

**Defense — zone parameters:**

The parameters are derived from the OpenCV colour gamut geometry, not guessed:

- **Yellow hue band `[12, 30)`:** In OpenCV hue (0–179), pure yellow sits at H ≈ 15–30 and green at H ≈ 40–80. The lower bound `H ≥ 12` excludes orange-red (H 0–11) — this is the red/rot leak fix. The `20`/`30` boundaries are the centre of the green–yellow transition.
- **Saturation thresholds (50 core / 100 border):** Below S = 50 a "yellow" pixel is too desaturated to distinguish from faded green. The stricter S ≥ 100 in the 20–30° border zone prevents pale/lime greens from being counted as yellow.
- **`a* ≥ 20` (red guard):** On the Lab `a*` axis, green is strongly negative, ripe yellow is near zero, and rot/bruise tissue is strongly positive. The 20 threshold sits above any legitimate ripeness yellow (a* ≈ −10 to +15) and below typical rot tissue (a* ≈ +30 to +70).
- **`b* > 5` (yellow confirmation):** Ripe yellow has strongly positive `b*`. The floor rejects achromatic residue.
- **Glare `S ≤ 40 & V ≥ 150` / shadow `V < 45`:** Specular highlights are near-white (low saturation, high value); shadows are dark (low value). Both have unreliable hue and are excluded.

These boundaries are geometrically grounded, but they are **theoretically derived** — empirical calibration against hand-labelled pixel patches and human-graded samples is the FYP 2 task. A calibration tool (`color_calibration.py`) is in place to sweep these thresholds against labelled data and set them empirically.

**Defense — grade thresholds (5%, 20%):**

FFV-15 Class I says "slight defect in colouring" — no number — and Class II caps colouring defects at one-third (33%). The pipeline's 5%/20% are conservative operationalisations. Setting the pipeline threshold exactly at 33% would mean borderline cucumbers at 32% yellow pass as Grade B, at the edge of the standard's tolerance and with no margin for the HSV measurement's calibration uncertainty (camera white balance, colour temperature). Starting conservative means false rejections are possible but false acceptances are less likely. The thresholds move toward the standard's values during FYP 2 calibration.

**One-liner:** *"The zone parameters come from HSV/Lab gamut geometry; the grade thresholds are conservative operationalisations of FFV-15's qualitative Class I 'slight' and Class II 'one-third' — both to be set empirically in FYP 2."*

---

### Attack 3 — "HSV is sensitive to lighting. Your system breaks outside the lab."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Moving a light or changing cameras will shift all your HSV readings. How is this usable in any real environment?"*

**Defense:**

Three mitigations are in place: an industrial light hood constrains lighting temperature and intensity; the glare **and shadow** gates flag and reject images where over/under-exposure makes colour analysis unreliable; and FYP 2 adds a white-balance calibration step at startup (Macbeth ColorChecker). FYP 1 is a correct proof-of-concept under controlled conditions — lighting robustness is a documented FYP 2 task.

---

### Attack 4 — "A bruised cucumber yellows from damage, not ripening. You're conflating two quality issues."

**Who asks this:** Either panelist.

> *"Bruising causes the same yellow discolouration as over-ripening. Your HSV module can't tell them apart."*

**Defense:**

The three-criteria design handles this, and now the colour module itself partially separates them: bruise/rot tissue is strongly red on the `a*` axis and is routed to the red/rot zone (`other_pct`), not counted as yellow. Ripening yellow is `a*`-neutral. The defect module independently flags the bruise. The standard itself doesn't distinguish ripening-yellowing from bruise-yellowing in the colour criterion — any significant yellowing lowers the grade — so catching it in two criteria is the correct, conservative outcome.

---

### Attack 5 — "Why use machine vision for colour? A human can judge colour by eye instantly."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Colour grading is a simple visual task. Why build a CV system for something a trained inspector does in one second?"*

**Defense:**

Human colour perception is subjective and inconsistent — different graders classify borderline cases differently, and perception degrades under fatigue. The standard specifies a surface-percentage concept (e.g., up to one-third yellowing for Class II); a human cannot measure percentage area by eye — they estimate. Machine pixel counting measures that fraction directly in under 100 ms, with the same threshold applied identically to every cucumber regardless of operator.

---

### Attack 6 — "Why not train a CNN to classify green/yellow directly?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"A simple CNN could learn 'mostly green' vs 'significantly yellow' with high accuracy. Why fall back to thresholding?"*

**Defense:**

Thresholding is not a fallback — it is the superior method for this geometry:

**1. The standard measures a percentage, not a label.**
FFV-15 grades by how much of the surface is discoloured. A CNN outputs "Grade A/B"; it does not tell me "23% of the surface is yellow." If the standard changes 33% to 30%, I change one number; a CNN needs new labelled data and no guarantee it learns the new boundary.

**2. Two classes ~40 hue units apart do not need a neural approximator.**
Green ≈ H 40–80, yellow ≈ H 15–30. A CNN trained on this would ultimately learn to threshold the hue channel at roughly H = 30–40 — exactly what the gate computes deterministically. Nuraini needed two colour spaces *and* LDA because their six tomato classes are only 10–20° apart.

**3. A pixel-labelled training set is expensive and noisy.**
Learning "% yellow surface" needs thousands of per-pixel ground-truth labels with the same human-disagreement noise as the defect model. The HSV/Lab gate computes those labels geometrically from the colour space itself.

**One-liner:** *"A CNN classifies green vs yellow; my gate measures the percentage of each — which is what FFV-15 actually specifies. Two classes ~40 hue units apart don't need a network; Nuraini needed one only because their six classes are 10–20° apart."*
