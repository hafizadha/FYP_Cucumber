# HSV Colour Analysis — Adaptive Two-Zone Gating

---

## How It Works

Colour analysis determines cucumber ripeness by measuring the proportion of the surface that is green versus yellow. A fully green cucumber is premium; significant yellowing indicates over-ripeness and lower grade.

### Why HSV Instead of RGB or CIELAB?

| Colour Space | Hue/Chroma Separation | Lighting Robustness | Complexity |
|---|---|---|---|
| **RGB** | None — R, G, B all mix brightness and colour | Poor | Low |
| **HSV** | Hue (colour) separated from Value (brightness) | Good | Low |
| **CIELAB** | Perceptually uniform; L* separated from a*, b* | Excellent | High |

**HSV is chosen** because:
- It separates the **Hue channel** (which discriminates green vs yellow) from the **Value channel** (brightness/lighting variation). This makes the classifier robust to shadows and specular highlights.
- CIELAB's perceptual uniformity is valuable when measuring subtle shade differences between varieties — overkill for a two-class (green / yellow) binary separation where the hue distance is large (~60°).
- HSV is computationally lighter and natively supported in OpenCV's `cv2.cvtColor(BGR2HSV)`.

### Three-Zone Pixel Classification

Every valid (non-background) pixel within the cucumber mask is classified into one of three **mutually exclusive** zones:

**Zone 1 — Glare (Specular Highlight)**
```
Condition: Saturation ≤ 40 AND Value ≥ 150
```
Specular highlights wash out the hue — a highly reflective green surface appears white/grey. Including these pixels in the colour percentage would introduce noise. Glare pixels are **excluded** from analysis.

**Glare Guard:** If glare pixels exceed 40% of the cucumber surface, the entire analysis is flagged as unreliable (image rejection).

**Zone 2 — Yellow (Adaptive Two-Zone Gating)**

A single fixed saturation threshold for yellow would either:
- Include pale greens (too loose), or
- Exclude faded yellows like over-ripe market cucumbers (too strict).

The two-zone gate solves this:
```
Core yellow  (H < 20°): Saturation ≥ 50   → includes faded, desaturated yellows
Border zone  (H 20–30°): Saturation ≥ 100  → strict; rules out pale/lime green
```
This matches the perceptual boundary between green and yellow as perceived by human graders.

**Zone 3 — Green**
All remaining valid pixels (not glare, not yellow) are classified as green.

### Grade Assignment

```
yellow_pct = yellow_pixels / (total_mask_pixels - glare_pixels)

Grade A (Class I):  yellow_pct < 5%   AND green_pct ≥ 90%
Grade B (Class II): 5% ≤ yellow_pct < 20%
Grade C (Class III): yellow_pct ≥ 20%
```

Thresholds aligned with UN/ECE FFV-26: Class III cucumber may have ≤ 1/5 surface discoloured (20%) — exceeding this → reject.

> **Note:** Thresholds are theoretical placeholders derived from the standard. Empirical calibration is a FYP 2 task.

---

## Justification for Using HSV Adaptive Two-Zone Gating

**1. Hue separation from brightness is essential for robustness.**
Market sorting environments have overhead lighting, shadows from adjacent cucumbers, and surface sheen. RGB classifiers fail because the same green surface produces wildly different (R,G,B) values under bright vs dim lighting. HSV's Hue channel is largely invariant to this.

**2. Adaptive gating handles the green-yellow boundary zone.**
The transition from green to yellow in ripening cucumbers is gradual — there is no sharp biological boundary. A single Hue threshold at 30° would misclassify lime-green (pale, desaturated green) as yellow. The two-zone gate handles this by applying different Saturation thresholds in the core-yellow and border zones, matching human visual perception.

**3. Glare rejection prevents false grade inflation.**
Without glare rejection, a highly reflective cucumber photographed under strong lighting would have its specular highlights classified as "neither green nor yellow" — potentially masking actual yellow patches. The glare gate explicitly excludes these unreliable pixels and rejects images with excessive specular coverage.

**4. Direct operationalisation of the international standard.**
UN/ECE FFV-26 defines colour grades in terms of percentage of surface discoloration. HSV-based pixel counting directly measures this percentage. The method is semantically aligned with the standard's own measurement concept.

**5. Peer-reviewed literature validates HSV for produce colour classification at this problem complexity.**
Nuraini et al. (2023) built a tomato ripeness classifier using CIELAB + HSV combined, achieving 88.19% accuracy across six ripeness stages (Mature Green → Breaker → Turning → Pink → Light Red → Red Ripe). Critically, they needed *both* colour spaces because adjacent stages such as Breaker vs Turning are nearly visually identical — the subtle ΔE difference required CIELAB's perceptual uniformity to resolve. For my two-class problem (green vs yellow, ~70° hue separation), HSV alone provides equivalent discriminative power without the calibration overhead CIELAB demands. Nuraini's paper shows exactly when CIELAB is necessary and when it is overkill.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Why not CIELAB? It's the international standard colour space for food colour measurement."

**Who asks this:** Dr. Woo Chaw Seng.

> *"Food colour standards use CIELAB because it's perceptually uniform. HSV is an engineering approximation. Shouldn't a standards-aligned grader use CIELAB?"*

**Defense:**

CIELAB's perceptual uniformity matters when colour distances are small. Nuraini et al. (2023) needed CIELAB + HSV combined specifically to distinguish adjacent tomato ripeness stages where hue difference is under 10°. My two classes — green (~90–130°) vs yellow (~15–30°) — are separated by ~70° of hue; HSV alone provides equivalent discriminative power without calibration overhead. CIELAB also requires white-point calibration per camera, which is impractical without a calibrated colorimeter in a student lab.

---

### Attack 2 — "Your four threshold parameters look arbitrary — H<20°, S≥50, etc. How were they derived?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"You have four parameters in your yellow gate. How were these derived? Different cameras will produce completely different HSV readings."*

**Defense:**

The boundaries come from the OpenCV HSV gamut geometry: pure yellow is H≈15–25, pure green H≈60–80, so H=20° is the midpoint of the perceptual transition zone. Saturation thresholds separate near-achromatic glare pixels (S≤40) from faded yellows (S≥50) and pale greens misread in the border zone (S≥100). These are theoretically grounded placeholders — empirical calibration via Macbeth ColorChecker is the FYP 2 task.

---

### Attack 3 — "HSV is sensitive to lighting. Your system breaks outside the lab."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Moving a light or changing cameras will shift all your HSV readings. How is this usable in any real environment?"*

**Defense:**

Three mitigations are in place: an industrial light hood constrains lighting temperature and intensity; the glare gate flags and rejects images where over-exposure makes colour analysis unreliable; and FYP 2 adds a white-balance calibration step at startup. FYP 1 is a correct proof-of-concept under controlled conditions — lighting robustness is a documented FYP 2 task.

---

### Attack 4 — "A bruised cucumber yellows from damage, not ripening. You're conflating two different quality issues."

**Who asks this:** Either panelist.

> *"Bruising causes the same yellow discolouration as over-ripening. Your HSV module can't tell them apart."*

**Defense:**

The three-criteria design handles this: a bruised cucumber is flagged by both the colour module (yellow pixels, regardless of cause) and the defect module (bruise-associated surface changes). The standard itself doesn't distinguish ripening-yellowing from bruise-yellowing in the colour criterion — any significant yellowing lowers the grade. Catching it in two independent criteria is the correct, conservative outcome.

---

### Attack 5 — "Why use machine vision for colour? A human can judge colour by eye instantly."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Colour grading is a simple visual task. Why build a CV system for something a trained inspector does in one second?"*

**Defense:**

Human colour perception is subjective and inconsistent — different graders classify borderline cases differently, and perception degrades under fatigue. The standard specifies an exact surface percentage threshold (e.g., ≤20% yellowing for Grade B); a human cannot measure percentage area by eye — they estimate. Machine HSV pixel counting measures that fraction directly in under 100ms, with the same threshold applied identically to every cucumber regardless of who is operating the system.

---

### Attack 6 — "Why not train a CNN to classify green / yellow directly? Deep learning handles colour classification well."

**Who asks this:** Dr. Woo Chaw Seng.

> *"A simple CNN could learn to classify 'mostly green' vs 'significantly yellow' with high accuracy. You already have YOLO in the pipeline. Why fall back to HSV thresholding for colour?"*

**Defense:**

This is the right question to ask, and the answer is that HSV thresholding is not a fallback — it is **the superior method for this specific problem geometry**, for three reasons:

**1. The standard measures surface percentage, not a label.**
UN/ECE FFV-26 grades by how much of the surface is discoloured — "≤ 1/5 surface yellowing for Class II." A CNN classifier outputs "Grade A" or "Grade B." It does not tell me "23% of the surface is yellow." HSV pixel counting directly measures that percentage. If the standard changes its threshold from 20% to 15%, I change one number. A retrained CNN would need new labelled data reflecting the new boundary with no guarantee the network learns it correctly.

**2. Two classes separated by 70° of hue do not need a neural approximator.**
Green cucumbers have H ≈ 90–130°; ripe yellow cucumbers have H ≈ 15–30°. The classes are ~70° apart — a large, perceptually obvious gap. A CNN trained on this problem would ultimately learn to threshold the hue channel at approximately H = 30–40°, which is exactly what my adaptive two-zone gate computes deterministically. Nuraini et al. (2023) used CIELAB *and* HSV *and* an LDA classifier for **six** tomato ripeness stages because those classes are only 10–20° apart and require learned feature combinations to distinguish. My two-class problem has separation so large that a deterministic gate achieves the same discriminative power without training data, without model variance, and without inference overhead.

**3. Training a colour classifier requires thousands of pixel-labelled images.**
For a CNN to learn "% yellow surface," it would need thousands of images with per-pixel ground-truth colour labels — the same annotation burden as my defect model, with the same noise problems (human graders disagree about borderline yellow-green patches). The HSV approach sidesteps all of that: the labels are computed geometrically from the colour space itself, not from noisy human judgements.

**One-liner:** *"A CNN classifies green vs yellow; my HSV gate measures the percentage of each. The standard asks for the percentage. Two classes 70° apart on the hue axis do not need a neural network to separate — Nuraini needed two colour spaces only because their six tomato classes are 10–20° apart."*
