# Curvature Analysis — Skeleton-and-Chord RMS Deviation Method

---

## How It Works

Curvature measures how "bent" a cucumber is relative to its own length. The method produces a single scale-invariant ratio usable regardless of cucumber size.

### Step-by-Step Algorithm

**Step 1 — Binary Mask Input**
The YOLOv11-seg model outputs a pixel-accurate binary mask for each cucumber instance. This mask is the sole input to the curvature module.

**Step 2 — Skeletonization**
Using `scikit-image.skeletonize()`, the binary mask is reduced to a **single-pixel-wide centreline** (medial axis). This centreline represents the cucumber's spine — the geometrical backbone running from tip to tip.

Why skeletonize instead of fitting an ellipse or polynomial?
- Handles non-uniform width (cucumbers taper at both ends).
- Works on arbitrary shapes without assuming symmetry.
- Preserves the full topology of the bend.

**Step 3 — Longest-Path Extraction**
Using `scikit-knn Skeleton` object, the topological skeleton graph is traversed to extract the **longest continuous path** (the main spine). Short branches caused by surface bumps or mask noise are discarded. This gives a clean, ordered sequence of (x, y) pixel coordinates representing the centreline.

**Step 4 — Chord Construction**
A straight line is drawn between the two **endpoints** of the extracted spine — this is the **chord**. The chord length (Euclidean norm) represents what the cucumber's length would be if perfectly straight.

**Step 5 — RMS Perpendicular Deviation**
For each point on the spine, the perpendicular distance to the chord line is calculated. The **Root Mean Square (RMS)** of all these distances is computed:

```
RMS_deviation = sqrt( mean( d_i^2 ) )   where d_i = perpendicular distance of point i from chord
```

**Step 6 — Normalisation (Curvature Ratio)**
```
curvature_ratio = RMS_deviation / chord_length
```

This normalisation makes the metric **scale-invariant** and **dimensionless** — a 10 cm cucumber and a 30 cm cucumber with the same relative bend produce the same ratio.

### Grading Thresholds

| Category | Condition | UN/ECE FFV-26 Mapping |
|---|---|---|
| **STRAIGHT** | ratio < 3% | Class I: ≤10 mm bend per 10 cm |
| **SLIGHTLY_CROOKED** | 3% ≤ ratio < 15% | Class II tolerance band |
| **CROOKED** | ratio ≥ 15% | Exceeds Class II → Reject |

> **Note:** These thresholds are theoretical placeholders derived from the standard's geometric tolerances. Empirical calibration against labelled samples is a FYP 2 task.

---

## Justification for Using Skeleton-and-Chord RMS

**1. Scale invariance is non-negotiable.**
Market cucumbers range from 10 cm to 40 cm. A pixel-count deviation metric would give artificially higher readings for longer cucumbers. The RMS/chord normalisation eliminates this artefact — the metric reflects the *proportion* of bend, not its absolute size.

**2. Skeletonization is the standard method for shape analysis of elongated objects.**
It is used in medical imaging (measuring spine curvature, scoliosis grading), road network analysis, and plant morphology. The method is well-established, with scikit-image providing a robust, tested implementation.

**3. RMS is more appropriate than max deviation.**
Taking the maximum perpendicular deviation would make the metric sensitive to a single noisy mask pixel. RMS averages across the entire spine, making it robust to local mask imperfections.

**4. Fully deterministic and auditable.**
Unlike ML-based shape classifiers, this method produces an interpretable number with a clear geometric meaning. A food inspector can verify a grade by measuring the physical bend with a ruler and comparing to the ratio. This auditability is essential for compliance with food safety regulations.

**5. Directly maps to the international standard's language.**
UN/ECE FFV-26 specifies curvature tolerances in terms of maximum bend per unit length — a geometric ratio. The RMS/chord metric is the natural, dimensionally consistent operationalisation of that specification.

**6. Validated by peer-reviewed literature using the same geometric principle.**
Clement et al. (2013) applied a chord-based curvature method to 360 Dutch cucumbers classified against the European Commission grading regulation (equivalent to UN/ECE FFV-26), achieving **99% classification accuracy** versus 84% for the ellipsoid method used as their baseline. Their method and mine share the same geometric principle — measure deviation from a straight reference line relative to object length. This is direct peer-reviewed confirmation that chord-based deviation is the correct operationalisation of the standard's language, not an ad hoc design choice.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Why RMS deviation? Menger curvature or a polynomial fit would be more mathematically rigorous."

**Who asks this:** Dr. Woo Chaw Seng.

> *"There are more rigorous measures — spline integrals, Menger curvature on point triplets. Why RMS deviation?"*

**Defense:**

The standard asks "is this cucumber too bent overall?" — not "where exactly is the bend?" Menger and spline measures produce a local curvature profile, not a single comparable number. RMS/chord gives one dimensionless ratio that maps directly to the standard's own language (≤10mm bend per 10cm). Kashyap et al. (2022) confirm this: RMS curvature correlated significantly (R²=0.093–0.164, p<0.001) as a global shape descriptor, while tortuosity index showed p=0.86 — no correlation.

---

### Attack 2 — "What if the binary mask is jagged or noisy? Ragged edges will corrupt the skeleton."

**Who asks this:** Dr. Woo Chaw Seng.

> *"YOLOv11 masks have ragged edges and noise pixels. These produce branching artefacts in the skeleton. How do you handle this?"*

**Defense:**

Morphological closing (dilation then erosion) is applied before skeletonization — it fills small holes and smooths jagged edges without distorting the cucumber's gross shape. After skeletonization, skan's longest-path extraction discards short spurious branches; surface noise produces 5–20 px branches while the true spine runs hundreds of pixels. Residual outlier points average out in the RMS computation.

---

### Attack 3 — "The skeleton doesn't reach the cucumber tips. Your chord is shorter than the actual cucumber."

**Who asks this:** Dr. Woo Chaw Seng.

> *"scikit-image's skeletonize terminates before narrow tapered tips. Your endpoints are inside the mask — doesn't this distort the metric?"*

**Defense:**

The tips are the straightest part of a cucumber — they contribute near-zero deviation to the RMS. Missing them barely changes the numerator while slightly shortening the chord denominator, producing a very slight over-estimation of the ratio. That bias is conservative and food-safety-correct: the system may reject a borderline straight cucumber but will never pass a crooked one. A FYP 2 fix is straightforward: extend each endpoint along the spine tangent to the nearest mask boundary pixel.

---

### Attack 4 — "Your thresholds are theoretical placeholders. How can you grade cucumbers if they haven't been validated?"

**Who asks this:** Either panelist.

> *"You admitted the thresholds are theoretical. So your grades are educated guesses. Doesn't this undermine the system?"*

**Defense:**

The metric is correctly implemented and geometrically sound — that is the FYP 1 deliverable. The thresholds are derived from the standard's tolerances (≤10mm/10cm ≈ 3% ratio for uniform bend); calibration against human-graded samples is the FYP 2 empirical validation milestone. FYP 1 proves the architecture works end-to-end; FYP 2 validates the numbers. These are two separate, planned deliverables.

---

### Attack 5 — "Why use machine vision for curvature? A human inspector can measure bend manually."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Traditional grading lines use human inspectors. Why build a CV system for something a person can assess visually in seconds?"*

**Defense:**

Human measurement takes 5–10 seconds per cucumber and is subjective — different inspectors apply the standard inconsistently. At sorting-line speeds (60+ pcs/min), manual curvature measurement cannot satisfy the ≤15s cycle time NFR. Machine vision produces a consistent dimensionless ratio in under 100ms and applies the same threshold to every cucumber without fatigue or variation. Consistency and throughput are the core arguments, not just accuracy.

---

### Attack 7 — "Why classical machine vision for curvature? Why not train a CNN to classify straight / slightly crooked / crooked directly from the ROI image?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"Deep learning classifiers are state-of-the-art. Golzar et al. (2024) achieved 94.14% classifying curvature with a CNN. Why go backwards to classical CV for this step?"*

**Defense:**

This attack conflates two different tasks: **classification** and **measurement**. Golzar et al.'s CNN outputs a category label — "straight", "curved", or "defective." My skeleton-chord method outputs a **dimensionless ratio** (RMS deviation / chord length). These are not equivalent.

The food standard (UN/ECE FFV-26) specifies a tolerance in geometric terms: "≤ 10 mm bend per 10 cm of length." That is a measurement, not a category. To certify that a cucumber meets Class I, I need a number that maps onto the standard's own geometry — not a black-box label that learned to approximate it.

Three concrete reasons classical CV is the **correct** tool here, not a weaker substitute:

**1. Auditability and standards compliance.**
A food inspector, a farmer, or an auditor can verify my grade: measure the bend with a ruler, divide by the length, compare to the 10% tolerance. A CNN's internal representation cannot be externally verified — there is no way to prove that its "slightly crooked" category boundary corresponds to the standard's 10 mm/10 cm line, or that it hasn't learned a spurious correlation from the training set.

**2. Feature separation is already large — a neural approximator adds nothing.**
The three curvature categories (straight, slightly crooked, crooked) correspond to 0–3%, 3–15%, and 15%+ RMS deviation. These are wide, well-separated bands. A CNN trained to classify them would learn to approximate the same geometric boundary my formula computes exactly. You do not need a neural network to approximate a formula you can write in three lines of code.

**3. Kashyap et al. (2022) validates the metric, not a black-box.**
Kashyap et al. compared four curvature metrics on 127 coronary geometries. RMS curvature correlated significantly with the geometric property of interest (p < 0.001, R² = 0.093–0.164). The simpler tortuosity index — the "CNN-equivalent" ratio metric — showed **no significant correlation** (p = 0.86). This confirms that the geometric computation I use is a meaningful measure, independently of any training data. A CNN would have to learn this geometry from scratch on a small dataset — with no guarantee it learns the right thing.

**One-liner:** *"Golzar's CNN can say 'slightly curved.' My skeleton method can say '7.3 mm per 10 cm — Class I.' The food standard asks for the second answer."*

---

### Attack 6 — "Why not a depth sensor for true 3D curvature instead of a 2D projection?"

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"A cucumber bent toward the camera would appear straight in 2D. Why not measure true 3D curvature with LiDAR or structured light?"*

**Defense:**

Cucumbers are placed flat on a tray, so the dominant bending axis is in the image plane — 2D captures the primary curvature component. Commercial sorting systems (Aweta, Greefa) use 2D camera-based curvature grading industrially; the constraint is accepted in practice. RGB-D sensors add cost and calibration complexity that isn't justified for a student platform. 3D stereo is a documented FYP 2+ extension.
