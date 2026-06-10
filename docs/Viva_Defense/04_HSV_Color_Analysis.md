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

### A/B/C Grading Narration — Colour Criterion

```
yellow_pct = yellow_pixels / (total_mask_pixels - glare_pixels)
```

**Grade A (ColourGrade A — Class I eligible):** `yellow_pct < 5%`
The cucumber surface is predominantly green with minimal yellowing. This cucumber meets the Class I colour standard and places no ceiling on the final grade — if curvature and defects also pass Class I, the cucumber can achieve Grade A.

**Grade B (ColourGrade B — Class II ceiling):** `5% ≤ yellow_pct < 20%`
Noticeable yellowing is present but within the tolerance range for usable produce. Grade A is ruled out; Grade B is the maximum achievable regardless of curvature and defect results.

**Grade C (ColourGrade C — hard veto):** `yellow_pct ≥ 20%`
Significant yellowing indicates over-ripeness or advanced spoilage. Grade C is assigned as a hard veto — no curvature or defect result can override this.

**Why 5% and 20%, not the standard's 10% and 33%?**
UN/ECE FFV-26 specifies Class I as "≤ 1/10 (10%) yellowing" and Class II as "≤ 1/3 (33%) yellowing." The pipeline's thresholds (5% and 20%) are **more conservative** — a cucumber that the standard would permit as Class I (up to 10% yellow) is downgraded to Class II by the pipeline (Grade A threshold = 5%). This conservative bias is intentional for two reasons:

1. **Food safety direction**: False rejection (calling a Grade A cucumber Grade B) is economically wasteful but food-safe. False acceptance (passing a Grade C cucumber as Grade B) is the dangerous failure mode. Conservative thresholds bias toward rejection.
2. **FYP 2 calibration will adjust them**: These are theoretical starting points. Empirical calibration against human-graded cucumber samples in FYP 2 will move the thresholds toward the standard's 10%/33% values if the calibration data supports it.

> **Note:** All grade thresholds are theoretical placeholders. Empirical calibration against human-graded samples is a FYP 2 task.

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

### Attack 2 — "Your threshold parameters look arbitrary — H<20°, S≥50, etc. How were they derived? And your grade thresholds (5%, 20%) don't match the standard's values (10%, 33%)."

**Who asks this:** Dr. Woo Chaw Seng — this is his sharpest methodological attack.

> *"You have four HSV parameters and two grade percentage thresholds. None of them match the food standard's exact numbers, and none appear to have been empirically derived from data. These are guesses."*

**Defense — HSV zone parameters:**

The parameters are derived from the OpenCV HSV colour gamut, not guessed:

- **H < 20° (core yellow boundary):** In OpenCV HSV, pure yellow sits at H ≈ 15–25°. Setting H = 20° as the core yellow boundary places the gate at the centre of the yellow gamut range. Green sits at H ≈ 60–80°; the H = 20°/30° boundary is the geometric midpoint of the perceptual green-yellow transition zone.
- **S ≥ 50 (core yellow saturation):** Below S = 50, a nominally "yellow" pixel is too desaturated to reliably distinguish from a faded green or a lit grey tray surface. The 50 value is the minimum saturation at which Hue is a reliable discriminator — below this, Value dominates the perceived colour.
- **H 20–30°, S ≥ 100 (border zone):** The 20–30° hue range includes both faded yellow and lime/pale green depending on saturation. A strict S ≥ 100 requirement in this zone prevents pale greens from being classified as yellow, while still admitting genuinely desaturated yellows in the core zone.
- **S ≤ 40 AND V ≥ 150 (glare):** Specular highlights produce near-white pixels — very low saturation and very high value. S ≤ 40 captures the achromatic range; V ≥ 150 ensures only bright pixels (highlights, not shadows) are excluded.

These boundaries are geometrically grounded in the HSV gamut. They are not arbitrary, but they are **theoretically derived** — empirical calibration with a Macbeth ColorChecker chart and actual cucumber samples under the deployment lighting is a FYP 2 task. The FYP 2 plan includes measuring the HSV values of a calibration cucumber set annotated by the collaborator, and adjusting the gate boundaries to minimise misclassification on the calibration set.

**Defense — grade percentage thresholds (5%, 20%) vs standard values (10%, 33%):**

UN/ECE FFV-26 specifies Class I as ≤ 10% yellowing and Class II as ≤ 33% yellowing. The pipeline uses 5% and 20% — both more conservative than the standard. This is intentional, not an error:

The standard's thresholds are *inspection tolerances* — the maximum yellowing an inspector should pass. Setting the pipeline's thresholds exactly at 10%/33% would mean borderline cucumbers at 9% yellow are classified Grade A. Given that:
1. The HSV measurement has calibration uncertainty (camera white balance, lighting colour temperature)
2. Human graders tend to err conservative on borderline cases

Starting from conservative thresholds (5%/20%) means false rejections are possible but false acceptances are less likely. The thresholds will be moved toward 10%/33% during FYP 2 calibration as empirical data shows where human graders actually draw the line.

**One-liner:** *"The HSV parameters are derived from gamut geometry, not guessed. The grade thresholds are conservative placeholders — stricter than the standard by design, to be calibrated toward 10%/33% in FYP 2."*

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
