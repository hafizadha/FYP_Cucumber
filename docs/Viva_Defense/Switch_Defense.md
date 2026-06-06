# Switch Defense — Defect Segmentation → OBB Detection

**Decision being defended:** Switching the defect analysis module from YOLOv11-seg (pixel-level instance segmentation) to YOLOv11-obb (Oriented Bounding Box detection).

**Governing principle:** Every measurement method in this pipeline must produce the measurement unit that the international food standard actually specifies for that criterion. When the method and the standard speak different units, the method is wrong — regardless of how technically defensible it appears in isolation.

---

## 1. The Standards Audit — What UN/ECE FFV-26 Actually Specifies Per Criterion

The original defect module design took the 10% and 33% thresholds from the colour analysis and applied them to defect severity. This section shows, from the standard itself, why that was a category error.

### 1.1 Colour (Yellowing) — Surface Fractions

UN/ECE FFV-26, Section II.C Classification, Colouring clause:

> **Class I:** *"not more than one-tenth of the total surface may show slight yellow or pale colouring"*
>
> **Class II:** *"not more than one-third of the total surface may show yellow colouring"*

The standard specifies colour tolerances as explicit **surface fractions**. This is the one criterion where computing `yellow_pixels / total_cucumber_pixels × 100%` and comparing against 10% and 33% is a direct, faithful implementation. The colour module's use of segmentation + HSV pixel counting is correct and unchanged.

### 1.2 Curvature (Shape) — Dimensional Ratio

UN/ECE FFV-26, Section II.C Classification, Shape clause (and Codex STAN 184-1993 §2.2):

> **Class I:** *"cucumbers must have a curvature not exceeding approximately 10 mm per 10 cm of length"*

The standard specifies curvature as a **dimensional ratio — millimetres of bend per 10 centimetres of length**. This is a scale-invariant, dimensionless measurement (mm/mm × 100 = %). The skeleton-chord RMS method produces exactly this: a dimensionless deviation ratio that is directly comparable to the standard's own language. This is why Clement et al. (2013) achieved 99% accuracy — they used the same chord-based geometric approach and showed it is the correct operationalisation of this clause.

### 1.3 Surface Defects (Rots) — Binary Presence/Absence

UN/ECE FFV-26, Section II.A Minimum Requirements (applies to ALL classes without exception):

> *"Cucumbers must be: free from abnormal external moisture; practically free from any foreign smell and/or taste; practically free from pests; practically free from damage caused by pests affecting the flesh; **free from decay**."*

Section II.C Classification further states for Class I and Class II:

> *"Tolerances are not provided for decay — produce showing signs of rot or internal breakdown is excluded from all classes regardless of extent."*

This is a **categorical, binary criterion.** The standard does not say "up to X% rot coverage is acceptable for Class II." It says rot is an unconditional disqualifier. There is no tolerance percentage, no sliding scale, and no fractional threshold. Any rot instance means reject.

The original design's weighted_defect_pct formula (`rot_pixels × 2.0 + scar_pixels × 1.0) / total_cucumber_pixels × 100`) treated rot as a threshold-gradable criterion with a 10% MINOR boundary. A cucumber with 8% rot coverage would receive MINOR → Grade B under the original design. Under the standard, the same cucumber is an unconditional reject. That is a food safety violation — not a simplification. Binary OBB rot detection with "any instance → Grade C veto" is the only implementation that correctly reflects the standard.

### 1.4 Surface Defects (Scars/Scratches) — Absolute Dimensions

UN/ECE FFV-26, Section II.C Classification, Surface Condition clause:

> **Class I:** *"slight skin blemishes that are healed and dry are allowed provided they do not materially affect the general appearance of the produce. Healed skin defects must not exceed a total length of 3 cm."*
>
> **Class II:** *"defects in skin condition are allowed provided the produce retains its essential characteristics as regards quality, keeping quality and presentation. Total area of healed skin defects must not exceed 4 cm²."*

The standard specifies scar tolerances as:
- Maximum individual defect **length in centimetres** for Class I
- Maximum total defect **area in cm²** for Class II

These are absolute, real-world dimensional measurements. They are not fractions of the cucumber's surface area. A Class I cucumber is allowed scars up to 3 cm in total length — that threshold is the same whether the cucumber is a 10 cm gherkin or a 30 cm English cucumber. The standard deliberately chose absolute units, not relative fractions, because defect SIZE (how large the damage is in the world) is what matters — not defect PROPORTION (what share of the surface it occupies).

### 1.5 The Category Error in the Original Design — Summary

| Criterion | FFV-26 specifies | Original module computed | Match? |
|---|---|---|---|
| Colour (yellowing) | Surface fraction (1/10, 1/3) | `yellow_px / cucumber_px × 100` | **✓ Correct** |
| Curvature | Dimensional ratio (mm per 10 cm) | RMS deviation / chord length | **✓ Correct** |
| Rots | Binary presence/absence — no tolerance | `rot_px × 2.0 / cucumber_px × 100` vs 10% threshold | **✗ Wrong — food safety error** |
| Scars | Absolute length (≤ 3 cm) / area (≤ 4 cm²) | `scar_px × 1.0 / cucumber_px × 100` vs 10%/33% | **✗ Wrong — imported colour metric** |

The 10% and 33% thresholds for defects were borrowed directly from the colour analysis. The colour surface fractions (1/10 = 10%, 1/3 = 33%) appear nowhere in the standard's defect clauses. They were misapplied from one clause to another. The original design's defect module was measuring the wrong thing — and comparing it against thresholds that belong to a different criterion.

---

## 2. Why OBB Detection Is the Correct Replacement

### 2.1 OBB Provides the Measurements FFV-26 Actually Specifies

For **rots**: OBB detection returns a count of rot instances. Any count > 0 → Grade C hard veto. This is binary — which is exactly what the standard requires. No further measurement is needed.

For **scars**: OBB detection returns an oriented bounding box per scar instance. From each OBB:
- **Major axis** = defect length → converted to mm/cm via depth camera scale → compared against the Class I "≤ 3 cm total length" clause
- **OBB area** = defect extent → converted to mm²/cm² → compared against the Class II "≤ 4 cm² total area" clause

These are the quantities the standard specifies. OBB detection produces them. Pixel segmentation did not — it produced a pixel count that had to be divided by cucumber size to get a fraction, and that fraction had no equivalent in the defect clauses of the standard.

### 2.2 Why Oriented Bounding Box, Not Standard Axis-Aligned Bounding Box

Cucumbers lie at arbitrary angles on a sorting tray — they are elongated objects that are never perfectly horizontal or vertical. Their surface defects (scratches, scars) are typically elongated in the same direction as the cucumber's long axis.

For a scratch that lies at 45° to the image axes, a standard axis-aligned bounding box (AABB) encloses the scratch at its diagonal:
- Actual scratch length: L mm
- AABB major diagonal: L × √2 ≈ 1.41 × L mm

This is a 41% overestimate of defect length. If the standard says "defects not exceeding 30 mm" and the actual scratch is 25 mm, an AABB would report ~35 mm — incorrectly triggering a Grade C veto for a cucumber that should pass Class I.

An OBB aligns with the defect's actual orientation. Its major axis gives the true length, irrespective of how the scratch is oriented relative to the image frame. For a standards-compliance pipeline where the threshold is expressed in millimetres, geometric accuracy matters — OBB delivers it.

### 2.3 The Clement Principle — Each Criterion's Measurement Must Match Its Standard Clause

Clement et al. (2013) validated their curvature method specifically because it produced measurements in the same units the standard uses — millimetres of deviation per centimetres of length. Clement explicitly compared this against competing methods that used pixel-relative measurements and found the dimensional approach achieved 99% accuracy against the standard vs 84% for the pixel-relative method. Their conclusion: when the standard specifies a dimensional threshold, the measurement method must also be dimensional to be certifiable against that threshold.

The same principle governs the defect module switch:
- Curvature standard clause: mm/10cm → curvature method: RMS/chord (dimensionless ratio of mm/mm) ✓
- Colour standard clause: surface fraction → colour method: pixel % ✓
- Scar standard clause: cm and cm² → defect method must output: cm and cm² ← OBB delivers this
- Rot standard clause: binary presence → defect method must be: binary detection ← OBB delivers this

---

## 3. Literature Review as Evidentiary Support

Each paper in the literature review supports the switch in a distinct, specific way.

### 3.1 Golzar et al. (2024) — The Measurement Gap OBB Closes

Golzar's CNN-GAP achieved **94.14% accuracy** classifying cucumbers as straight / curved / defective. The limitation identified in this project's gap statement: CNN-GAP outputs only a class label — it cannot produce a defect length measurement. The panel will likely ask why OBB is used instead of a classifier since Golzar achieved high accuracy.

**What Golzar proves for this switch:** The Golzar result is the ceiling for classification-based defect detection. 94.14% is excellent for producing a binary label ("defective / not defective"). But the standard does not grade cucumbers as "defective / not defective" — it grades them against dimensional thresholds (3 cm for Class I, 4 cm² for Class II). A Golzar-style classifier cannot say "this scratch is 22 mm — within Class I tolerance, proceed." OBB detection can.

The switch from segmentation to OBB is not a step down from Golzar; it is a step past Golzar. OBB detection produces the same binary label Golzar produces, plus the dimensional measurement Golzar cannot. For the grading task the standard defines, OBB strictly adds measurement capability that classification lacks.

### 3.2 Mia et al. (2021) — Binary Detection Validated at High Accuracy

Mia et al. (2021) achieved **93.23% accuracy** on cucumber disease recognition using MobileNetV2, classifying images as disease-present vs disease-absent across six disease categories. The methodology is binary detection at scale: given an image, determine whether a pathological condition is present.

**What Mia proves for this switch:** For the rot criterion — where the standard's rule is binary ("free from decay" → any rot = reject) — Mia's result validates that binary presence detection is a high-accuracy, academically legitimate approach to produce quality assessment. The switch adopts exactly this approach for rots: YOLOv11-obb detects rot instances (presence/absence), and any detection triggers the Grade C veto. Mia's 93.23% confirms the approach is capable of meeting the 70% NFR with architectural margin to spare.

Critically, Mia's binary approach is the *correct* operationalisation of the rot clause because the standard's own rot rule is binary. Using segmentation to compute a rot percentage would produce a measurement that has no corresponding threshold in the standard — there is no "tolerable rot percentage" to compare against. Mia's binary approach + any-detection-veto is the faithful implementation.

### 3.3 Liu et al. (2025) YOLO-Cucumber — The Disease vs Grading Distinction

Liu et al. (2025) achieved **93.8% mAP@50** at 218 FPS detecting five cucumber disease classes using YOLOv11-seg. Their justification for choosing segmentation over detection: "Deformable Convolutions were necessary to delineate the irregular pixel-level boundaries of disease lesions, which is required for differential diagnosis between disease types with similar macroscopic appearance."

**What Liu (2025) proves for this switch:** Liu's choice of segmentation was driven by the requirement for differential diagnosis between disease morphologies — a task that requires pixel-level boundaries to distinguish overlapping symptoms. Commercial quality grading is not disease diagnosis. The grading question for defects is not "what pathological process caused this mark?" but "how large is this mark — does it exceed the dimensional tolerance the standard sets?" Length and area measurements from OBB suffice for this question; pixel-level boundaries add precision the standard does not require. Liu (2025) chose segmentation for disease identification; this project uses OBB for quality grading — two different tasks with different measurement requirements.

Additionally, Liu (2025) chose YOLOv11-obb for aerial target detection in their parallel agricultural work — confirming that OBB is an appropriate, validated architecture within the same YOLO family for tasks requiring dimensional measurements of elongated objects.

### 3.4 Clement et al. (2013) — The Gold Standard for Standards-Aligned Measurement

Clement et al. (2013) classified 360 Dutch cucumbers against the European UNECE cucumber grading standard using a chord-based bending measurement. Their result: **99% accuracy** for the chord method vs **84%** for the ellipsoid approximation method. The chord method won by 15 points specifically because it measured what the standard measured — the geometric deviation of the centreline in mm per unit length.

**What Clement proves for this switch:** Clement establishes the principle that alignment between measurement method and standard language is itself a source of accuracy. When the standard says "≤ 10 mm per 10 cm," a method that produces mm-per-10cm measurements can be directly calibrated against that threshold. A method that produces a dimensionless pixel ratio cannot — it requires an assumed conversion that introduces error at the threshold boundary.

The same principle applies to defects. When the Class I standard says "healed defects not exceeding 3 cm in total length," a method that produces centimetre measurements can be directly calibrated against that threshold. Pixel-percentage requires a cucumber-size-dependent conversion to reach cm — introducing the same boundary error that Clement's ellipsoid method suffered. OBB length in mm avoids the conversion.

### 3.5 Paewboontra & Nimsuk (2024) — YOLO's Robustness on Shiny Produce Surfaces

Paewboontra & Nimsuk (2024) compared YOLOv5-seg vs Mask R-CNN on two-class defect detection (acceptable: scratches/scars; damaging: rots/bruising) across 917 rose apple images. YOLOv5-seg outperformed Mask R-CNN by **+23.98% F1** for defect detection. The study attributed Mask R-CNN's underperformance to high false positives caused by "brightness, shadow, and skin texture resembling defects" on the shiny surface of rose apples.

**What Paewboontra proves for this switch:** Cucumbers share the same optical surface challenge — smooth, slightly waxy skin with specular highlights that create localised bright/dark patches resembling defects. Paewboontra's findings confirm YOLO's architectural advantage on this exact problem: YOLO's confidence-based NMS suppresses texture false positives more effectively than Mask R-CNN's region-proposal architecture. YOLOv11-obb inherits this advantage; the same NMS suppression mechanism that made YOLOv5-seg outperform Mask R-CNN also makes YOLOv11-obb robust to cucumber skin texture artifacts.

Additionally, Paewboontra's result establishes the benchmark for defect detection performance: YOLOv5-seg achieved ~0.63 F1 for defect detection on 917 images. NFR3 targets 0.70 mAP@50, which is above this benchmark. OBB detection is an easier localisation task than pixel segmentation — detecting a defect to IoU ≥ 0.5 on a rotated box requires less precision than delineating the exact pixel boundary. This makes the 70% target more achievable under OBB than it was under segmentation, while being grounded in the same literature benchmark.

---

## 4. Updated Grading Thresholds — Standards-Referenced

### Step 1 — Rot Check (Categorical, Applied First)

```
IF rot_instance_count > 0:
    DefectCategory = SEVERE → Grade C hard veto (no further analysis)
```

**Standard basis:** UN/ECE FFV-26 §II.A Minimum Requirements: *"free from decay"* — applies to all classes without exception. There is no rot tolerance in the standard. Any detected rot = categorical reject.

---

### Step 2 — Scar Measurement (Dimensional)

```
scar_lengths_mm  = [OBB.major_axis_px × scale_mm_per_px  for each scar detection]
scar_areas_mm2   = [OBB.major_axis_px × OBB.minor_axis_px × scale_mm2_per_px2  for each]
max_scar_mm      = max(scar_lengths_mm)
total_scar_mm2   = sum(scar_areas_mm2)
```

| DefectCategory | Scar condition | Grade impact | Standard basis |
|---|---|---|---|
| **NONE** | No scar instances detected | None — Grade A eligible | FFV-26 Extra Class / Class I: no defects |
| **MINOR** | max_scar_mm ≤ 30 mm AND total_scar_mm2 ≤ 200 mm² | Grade B ceiling | FFV-26 Class I: *"healed skin defects not exceeding 3 cm in total length"* |
| **MAJOR** | max_scar_mm ≤ 50 mm AND total_scar_mm2 ≤ 400 mm² (4 cm²) | Grade B ceiling | FFV-26 Class II: *"total area of healed skin defects not exceeding 4 cm²"* |
| **SEVERE** | max_scar_mm > 50 mm OR total_scar_mm2 > 400 mm² | Grade C hard veto | Beyond Class II tolerance → reject |

**Calibration:** `scale_mm_per_px = (sensor_pixel_pitch_mm / focal_length_px) × depth_value_mm` — computed per-frame from the Astra depth camera's depth value at the cucumber centroid. The Astra provides synchronised RGB + depth, so scale is available for every graded cucumber without a separate calibration procedure.

---

## 5. Panel Attack Simulation

---

### Attack 1 — "You spent the entire methodology defending segmentation as the only way to measure defect coverage. Now you've abandoned it. You've contradicted your own argument."

**Who asks this:** Either panelist — this is the most direct attack.

**Defense:**

The methodology defended segmentation as the correct approach for measuring **surface fractions**. That argument is fully intact — for colour analysis. The colour module measures yellowing as a percentage of the cucumber surface (1/10 and 1/3 thresholds from FFV-26's colour clause), and segmentation is the correct tool for that task. That has not changed.

What changed is the discovery that the defect module was applying the colour module's measurement paradigm — surface fractions — to a criterion the standard measures entirely differently. The 10% and 33% thresholds used for defect severity were borrowed from the colour analysis. But FFV-26's defect clauses never mention surface fractions. They specify scar length (≤ 3 cm, Class I) and scar area (≤ 4 cm², Class II), with rots as a binary categorical reject.

The contradiction was in the original design, not in the switch. The original design said "FFV-26 requires percentages for defects" — that was false. FFV-26 requires dimensions for defects. The switch corrects that misreading. Each module now uses the measurement unit its own clause of the standard specifies:

| Criterion | FFV-26 clause unit | Module measurement | Tool |
|---|---|---|---|
| Colour | Surface fraction (%) | Yellow pixel % | Segmentation ✓ |
| Curvature | Dimensional ratio (mm/10cm) | RMS / chord | Skeleton ✓ |
| Scars | Absolute length (cm) / area (cm²) | OBB major axis → mm | OBB ✓ |
| Rots | Binary presence/absence | Instance count > 0 | OBB ✓ |

**One-liner:** *"The colour module stays segmentation-based because colour tolerances are surface fractions. The defect module switches to OBB because defect tolerances are centimetres and cm². The switch corrects a misreading of the standard, not the methodology."*

---

### Attack 2 — "Why didn't you catch this during FYP 1? It looks like you designed the defect module wrong."

**Who asks this:** Either panelist.

**Defense:**

FYP 1 was the requirements and architecture phase — its stated deliverable was a proof-of-concept pipeline, not a calibrated grading system. The pixel-percentage defect approach was a reasonable first operationalisation: it ranked defect severity monotonically (more defect pixels = worse grade), and the NONE/MINOR/MAJOR/SEVERE categories produced coherent outputs. The flaw was not in the ranking logic but in the measurement unit — the thresholds could not be directly derived from or verified against the standard's actual defect clauses.

This specific issue only became apparent during the threshold calibration planning for FYP 2. Calibrating the MINOR/MAJOR boundary required finding the standard's defect tolerances — and the search found not "10% of surface" (which is the colour threshold) but "3 cm total length" and "4 cm² total area." At that point the category error became visible.

The methodologically correct response is to fix the measurement unit before FYP 2 training begins — which is now. Fixing it after training the defect model on pixel-percentage labels would be far more costly: the labels, the model, and the thresholds would all need to be redone. Catching and correcting a measurement unit error before training is exactly what the FYP 2 planning phase is for.

---

### Attack 3 — "If the defect standard uses centimetres, why didn't you just use segmentation and then convert the pixel area to cm²? Why does OBB change anything?"

**Who asks this:** Dr. Woo Chaw Seng — this is the most technically precise attack.

**Defense:**

This is a valid observation. In principle, a segmentation mask can be converted to cm²: `defect_area_cm2 = defect_pixels × (mm_per_pixel)² / 100`. If this conversion is accurate, segmentation could also produce the dimensional measurement.

Three reasons OBB is preferable for this specific measurement:

**First — geometric accuracy for length.** The Class I threshold is expressed as a maximum *length* (≤ 3 cm), not area. A segmentation mask gives pixel area, not length. Deriving length from a pixel mask requires fitting an axis-aligned bounding box (overestimates angled defects by up to 41%) or fitting an ellipse (introduces fitting error for irregular scar shapes). OBB directly returns the major axis — the actual length of the elongated defect — with no fitting step.

**Second — the area measurement for scars is an approximation in both cases.** A scar is a surface feature on a three-dimensionally curved cucumber. Both OBB area and pixel mask area are 2D projections of a 3D surface — neither is the true surface area without a 3D mesh reconstruction. Given that both methods approximate, OBB's approximation (major axis × minor axis) is geometrically equivalent to the segmentation mask's bounding area for typical scar shapes, and computationally cleaner.

**Third — the rot criterion renders segmentation's precision unnecessary.** The standard's rot criterion is binary. Segmentation's pixel precision contributes nothing to a binary decision. OBB detection answers "is there a rot instance?" directly; segmentation answers the same question less efficiently by first producing a mask, then checking if any mask pixels exist. For a criterion where precision beyond presence/absence has no standards basis, segmentation's additional complexity has no corresponding measurement benefit.

The better question is: "Why would segmentation ever have been the right choice for a dimension-graded criterion?" The answer is that it was not — which is what the switch acknowledges.

---

### Attack 4 — "The OBB bounding box area is not the same as the actual defect area. You're introducing measurement error."

**Who asks this:** Dr. Woo Chaw Seng — geometric measurement precision.

**Defense:**

This is correct — OBB area is an approximation of defect area, not an exact measurement. Specifically, OBB area = major axis × minor axis, which overestimates concave defect shapes. For a perfectly elliptical defect, OBB overestimates the actual area by a factor of π/4 ≈ 1.27.

However, three points put this approximation in perspective:

**First — pixel segmentation area is also an approximation of the true 3D surface area.** Both methods project a 3D curved surface onto a 2D image plane. On a cucumber with 3–5 cm diameter, the curvature introduces up to ~8% area underestimation for defects on the curved sides of the cucumber (defects closer to the edge are foreshortened). This 3D-to-2D projection error is present in both segmentation and OBB approaches and is unrelated to the choice between them.

**Second — the standard's own tolerance bands are wide enough to absorb this error.** The Class II threshold is 4 cm². A scar at 3 cm² has 25% margin before crossing the threshold. A 27% OBB overestimate would only misclassify a scar at 3.15 cm² as exceeding 4 cm² — and would correctly classify scars at ≤ 3.15 cm² as passing. For the standard's tolerance bands, the practical impact is negligible.

**Third — conservative bias is food-safety-correct.** If OBB slightly overestimates defect area, borderline cases are more likely to receive Grade B or C than Grade A. The system is biased toward rejection, not acceptance. This is the correct behaviour for a food safety grading system: it is safer to over-reject (lose some Grade A revenue) than to under-reject (allow substandard produce into premium bins). The curvature module already uses the same conservative philosophy — thresholds are aligned to the standard's limits, not relaxed.

---

### Attack 5 — "Your food standard says '3 cm total scar length' but you've set 30 mm as your Class I threshold and 50 mm as your Class II threshold. The Class I threshold exactly matches the standard but Class II doesn't. Why?"

**Who asks this:** Dr. Woo Chaw Seng — detailed standards knowledge challenge.

**Defense:**

This is a sharp reading. The standard specifies for Class I: "healed defects not exceeding 3 cm in total length." My threshold of 30 mm (= 3 cm) for the MINOR boundary directly mirrors this. This is a faithful implementation.

For Class II, the standard transitions from a length specification to an area specification: "total area of healed skin defects not exceeding 4 cm²." My MAJOR threshold uses the area specification (400 mm² = 4 cm²) rather than setting a length threshold, because the standard itself changes measurement unit between Class I and Class II. The 50 mm scar length for SEVERE is a secondary guard: a scar longer than 50 mm (5 cm) likely exceeds the 4 cm² area threshold regardless of width, but any individual scar of that length also "materially affects the appearance" — which the standard invokes as a general quality criterion for Class II.

These thresholds are theoretical calibration points mapped to the standard's exact language, consistent with how the curvature thresholds are stated — as theoretical placeholders aligned to the standard's numbers, subject to empirical calibration in Module 3 (FYP 2). The contribution is the measurement framework (OBB length and area in dimensional units), not the specific threshold numbers, which are calibrated in FYP 2.

---

### Attack 6 — "You said rots are a categorical reject with no tolerance. But the standard says 'practically free from decay.' The word 'practically' suggests some tolerance is allowed."

**Who asks this:** Dr. Woo Chaw Seng — precise standards language challenge.

**Defense:**

"Practically free" is standard Codex/UNECE language for the minimum requirements section, and it is a defined term. In UN/ECE standards, "practically free" is used for criteria where mechanical or biological contamination can never be completely eliminated and where a market-specific tolerance is set in the IV. Tolerances section. The decay/rot criterion, however, is one of the few where UN/ECE FFV-26 provides no tolerance in §IV — it does not appear in the tolerance table at all, which means zero tolerance is intended.

The practical interpretation used by inspectors: "free from decay" = no visible rot, no soft tissue breakdown, no fungal growth. A single instance of bacterial soft rot visible to the naked eye disqualifies the cucumber. This is consistent with Codex Alimentarius STAN 184-1993, which similarly lists freedom from decay as an absolute minimum requirement with no class-specific tolerance.

The binary OBB detection rule (any rot instance → Grade C) correctly implements this. The "practically" qualifier does not introduce a tolerance percentage — it acknowledges that invisible microscopic decay cannot be detected by visual inspection, and this standard, like all visual grading standards, is applied to what is visually detectable.

---

### Attack 7 — "Why do you need OBB specifically? Couldn't standard YOLO detection (axis-aligned boxes) achieve the same result?"

**Who asks this:** Dr. Woo Chaw Seng or Dr. Narsimlu Kemsaram.

**Defense:**

For the **rot criterion**, axis-aligned detection is sufficient — the measurement needed is binary presence/absence, and any bounding box (OBB or AABB) delivers that. Standard detection would work.

For the **scar criterion**, the standard requires scar *length* in centimetres. Length is a directed measurement — it is the extent along the scar's primary axis. For a scratch that lies at 45° to the image axes:

```
True scar length:     L mm
AABB major diagonal:  L × √2 ≈ 1.41 × L mm   (41% overestimate)
OBB major axis:       L mm   (exact)
```

At the Class I threshold of 30 mm: a scar that is 25 mm long (should pass) would measure ~35 mm under AABB — triggering the MAJOR threshold and a Grade B rating instead of the correct Grade A. At scale, this false-downgrade rate accumulates as a consistent overestimation bias, degrading grading accuracy for any cucumber with angled surface marks.

Cucumbers are elongated objects and are placed on sorting trays at arbitrary orientations. Their scratches run along or across the cucumber's axis — rarely horizontally or vertically relative to the camera frame. The AABB length overestimation is not occasional; it is systematic for any tray where cucumbers are not perfectly axis-aligned. OBB is not a technical preference — it is a geometric necessity for accurate length measurement of a real-world elongated defect on an elongated object.

---

## 6. The Central Argument in One Paragraph

The switch from defect segmentation to OBB detection is not a methodological retreat — it is a methodological correction. The original design imported the colour module's measurement paradigm (surface fraction) into the defect criterion without checking whether that paradigm matches the defect clauses of UN/ECE FFV-26. It does not: colour tolerances are fractions; defect tolerances are absolute dimensions. The Clement principle, validated at 99% accuracy in the literature, establishes that standards-aligned measurement — using the same units the standard specifies — is both the methodologically correct and the most accurate approach. OBB detection produces centimetres and cm², which is what the defect clauses specify. The binary rot rule produces presence/absence, which is what the rot clause specifies. For the first time, all three criteria in the grading pipeline now each use measurement units that directly correspond to the clauses of the international food standard that define them.
