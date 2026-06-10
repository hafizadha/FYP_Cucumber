# Defect Detection — YOLOv11-obb with Dimension-Based Severity Scoring

---

## How It Works

### The Switch: From Pixel-Percentage to OBB Detection

The defect analysis module started as a **pixel-percentage segmentation approach** — the original design computed `(rot_pixels × 2.0 + scar_pixels × 1.0) / total_cucumber_pixels × 100` and compared the result against 10% and 33% thresholds. These thresholds were inherited from the colour module. During FYP 2 threshold calibration planning, the source of those thresholds was traced to the standard — and the mismatch became apparent.

UN/ECE FFV-26's 1/10 and 1/3 surface fraction figures are **colour tolerances for yellowing**, stated under the Colouring clause. They appear nowhere in the Defects clause. The Defects clause specifies something entirely different:

- **Rots**: "free from decay" — categorical binary reject, no tolerance whatsoever across all classes
- **Scars**: "healed skin defects not exceeding a total length of 3 cm" (Class I) / "total area not exceeding 4 cm²" (Class II) — absolute dimensional measurements in centimetres and cm²

The original design had committed a category error: it imported a surface-fraction metric from one clause and applied it to a criterion that is measured in a completely different unit. The switch to OBB detection corrects this.

### How OBB Detection Maps to the Grading Standard

Every criterion in the pipeline now uses the exact measurement unit its FFV-26 clause specifies:

| Criterion | FFV-26 specifies | Module computes | Match |
|---|---|---|---|
| Colour (yellowing) | Surface fraction (1/10, 1/3) | `yellow_px / cucumber_px × 100` | ✓ |
| Curvature | Dimensional ratio (mm/10 cm) | RMS deviation / chord length | ✓ |
| **Rots** | Binary presence/absence | Instance count > 0 | ✓ |
| **Scars** | Length (cm) / area (cm²) | OBB major axis → mm, OBB area → mm² | ✓ |

This alignment is the Clement Principle: Clement et al. (2013) demonstrated that a measurement method achieving 99% accuracy vs the curvature standard does so specifically because it produces measurements in the same units the standard uses (mm per 10 cm). Their competing ellipsoid method produced pixel-relative measurements and achieved only 84%. The 15-point accuracy gap was entirely due to measurement unit mismatch. The defect module switch applies the same principle.

### Defect Taxonomy

| Category | Examples | FFV-26 Rule | Grade Outcome |
|---|---|---|---|
| **Rots** | Bacterial soft rot, wet decay, fungal growth | Categorical reject — "free from decay", no tolerance | Grade C hard veto |
| **Scars** | Mechanical scratches, spine marks, handling abrasions | Absolute dimensions: ≤ 3 cm length (Class I), ≤ 4 cm² area (Class II) | Grade B ceiling or Grade C veto |

### A/B/C Grading Narration — Defect Criterion Only

The defect detection output feeds directly into the rule-based grade fusion. Here is how each detection result maps to a final grade contribution:

**Grade A eligible (NONE):**
No defect instances detected in the cucumber ROI. The cucumber surface is free from both rot and scar. The defect criterion places no ceiling on the final grade — Grade A remains achievable if curvature and colour criteria also pass.

**Grade B ceiling (MINOR / MAJOR):**
One or more scar instances detected, but rot is absent and dimensional measurements are within tolerance:
- **MINOR**: `max_scar_mm ≤ 30 mm AND total_scar_mm² ≤ 200 mm²` — within Class I tolerance. Grade A is ruled out; Grade B is the maximum achievable.
- **MAJOR**: `max_scar_mm ≤ 50 mm AND total_scar_mm² ≤ 400 mm² (4 cm²)` — within Class II tolerance only. Grade A ruled out; Grade B is maximum.

Even MINOR/MAJOR defects cannot pull a cucumber down to Grade C on their own — a MINOR-scarred cucumber that also has perfect curvature and colour still grades B, not C.

**Grade C hard veto (SEVERE):**
Either (a) any rot instance detected — regardless of size, any single rot is a categorical reject under FFV-26 §II.A — or (b) scars exceed Class II limits (`max_scar > 50 mm OR total_scar_mm² > 400 mm²`). The veto is unconditional: a Grade C from defects cannot be overridden by perfect curvature or colour scores.

```
Step 1 — Rot check (runs first, categorical):
    if rot_instance_count > 0:
        defect_category = SEVERE → Grade C hard veto, stop

Step 2 — Scar measurement (dimensional):
    max_scar_mm    = max([obb.major_axis_px × px_to_mm  for each scar OBB])
    total_scar_mm2 = sum([obb.area_px × px_to_mm2       for each scar OBB])

    if   no scars detected              → NONE   (Grade A eligible)
    elif max ≤ 30mm AND total ≤ 200mm²  → MINOR  (Grade B ceiling)
    elif max ≤ 50mm AND total ≤ 400mm²  → MAJOR  (Grade B ceiling)
    else                                → SEVERE (Grade C hard veto)
```

**Calibration:** `px_to_mm = (sensor_pixel_pitch × depth_m) / focal_length_mm` — computed per-frame from the Astra depth value at the cucumber mask centroid. If depth is unavailable, the module flags `uncalibrated` in `GradeResult.flags` and applies a conservative estimated scale.

### Current Status

- **Dataset:** Defect images (rots and scars) annotated with oriented bounding boxes — FYP 2 annotation task.
- **Model training:** Scheduled for FYP 2.
- **FYP 1 state:** Module runs with a stub returning `DefectResult(category=NONE)`, allowing grading, dashboard and robot integration to operate during FYP 1.

---

## Justification for YOLOv11-obb

1. **Standard specifies dimensions, not fractions.** OBB major axis → mm (length for Class I), OBB area → cm² (area for Class II). These are the quantities the standard specifies. Pixel-percentage cannot produce them.
2. **Binary rot detection is the faithful implementation of the rot rule.** Any rot → Grade C. The previous approach could pass a cucumber with 8% rot coverage (below the misapplied 10% threshold) — a food safety error. OBB instance count > 0 is the correct operationalisation.
3. **OBB is the correct geometry for elongated defects.** A 45° scratch measured by AABB overestimates length by √2 (41%). OBB aligns with the defect's true orientation — major axis = actual length.
4. **OBB detection is an easier localisation task than segmentation.** mAP@50 with rotated-box IoU requires less precision than pixel-accurate masking. The 70% NFR is more achievable under OBB than it was under segmentation.
5. **YOLO is validated for produce defect detection.** Paewboontra & Nimsuk (2024): YOLOv5-seg outperformed Mask R-CNN by +23.98% F1 on rose apple defects, citing YOLO's NMS robustness to specular highlights on shiny produce surfaces — the same challenge on cucumber skin.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Your defect model isn't trained. A core criterion returns 'no defects' by default. How is this a complete system?"

**Who asks this:** Either panelist — most obvious attack point in the project.

**Defense:**

The distinction is between **architecture** and **trained weights**.

The architecture is complete: the `defect_detection_node` interface is defined, the dimensional OBB scoring logic is implemented, `grade_fusion_node` accepts and processes `DefectResult`, and the dashboard renders defect annotations. All of this was verified using mocked detection outputs where the stub returns controlled results for different defect severities.

What is missing is the trained YOLOv11-obb model file. This is deferred to FYP 2 for a principled reason: the annotation quality for OBB labels — particularly for scars, which require an oriented box aligned to the scratch direction — requires more care than polygon masks. Rushing annotation produces incorrect OBB orientations, which directly corrupt the dimensional measurements the module relies on.

FYP 1 deliverable is an architecture-validated proof-of-concept pipeline. The complete trained three-criteria system is the FYP 2 deliverable. This scope boundary is stated in the project requirements.

---

### Attack 2 — "You changed your defect module design between FYP 1 planning and now. You switched from segmentation to OBB detection. You've contradicted your own methodology."

**Who asks this:** Either panelist — this is the most direct attack on the switch.

**Defense:**

The methodology was not contradicted — a **measurement unit error in the original design was corrected**.

The original design argued that segmentation is the correct tool for defect analysis. That argument was based on an assumption that defect severity should be measured as a surface fraction — which is what segmentation naturally produces. The assumption was never verified against the food standard. When it was verified during FYP 2 calibration planning, the assumption proved false.

FFV-26 specifies defect tolerances as absolute dimensions (cm, cm²), not surface fractions. The colour module correctly uses surface fractions because FFV-26's colour clause is written in surface fractions. The defect module was using the colour module's measurement paradigm — surface fractions — for a criterion whose clause specifies a completely different unit. That was the error. The switch corrects the measurement unit, not the methodology.

The Clement Principle validates this correction directly: Clement et al. (2013) showed that aligning the measurement method's output unit with the standard clause's specified unit is the primary driver of grading accuracy — 99% vs 84%. After the switch, every criterion in the pipeline measures in the unit its own FFV-26 clause specifies:

| Criterion | FFV-26 clause unit | Module unit | Correct? |
|---|---|---|---|
| Colour | Surface fraction (%) | Pixel % | ✓ — unchanged |
| Curvature | mm/10 cm | RMS/chord ratio | ✓ — unchanged |
| Rots | Binary presence | Instance count > 0 | ✓ — corrected |
| Scars | cm and cm² | OBB major axis → mm, area → mm² | ✓ — corrected |

The contradiction was in the original design. The switch removes it.

**One-liner:** *"Segmentation produces surface fractions. The defect clause specifies centimetres. The original design was measuring the wrong thing against borrowed thresholds. The switch measures the right thing."*

---

### Attack 3 — "Why didn't you catch this in FYP 1? You designed the defect module wrong. That's a significant oversight."

**Who asks this:** Either panelist — follow-up to Attack 2.

**Defense:**

FYP 1 was the requirements and architecture phase. The stated deliverable was a proof-of-concept pipeline demonstrating end-to-end flow, not a calibrated grading system. The pixel-percentage approach was a reasonable first operationalisation: it ranked defect severity monotonically (more defect pixels = worse), and the NONE/MINOR/MAJOR/SEVERE categories produced coherent grade outputs during stub testing.

The measurement unit error only became visible during **threshold calibration planning** for FYP 2 — when the specific thresholds had to be derived from the standard. Searching for the standard's defect percentage tolerances returned no results, because the standard does not specify defect percentages. It specifies 3 cm and 4 cm². That was the trigger for the audit that identified the category error.

The methodologically correct response is to fix the measurement unit **before FYP 2 model training begins** — which is now. Fixing it after training the defect model on pixel-percentage labels would require relabelling the entire dataset, retraining the model, and recalibrating all thresholds. Catching and correcting a measurement unit mismatch in the planning phase rather than post-training is the right engineering decision.

---

### Attack 4 — "The standard says 'practically free from decay.' The word 'practically' suggests some tolerance is allowed for rots."

**Who asks this:** Dr. Woo Chaw Seng — precise standards language challenge.

**Defense:**

"Practically free" is a defined term in UN/ECE standards language. It is used in the Minimum Requirements section for criteria where microscopic or biological contamination can never be completely eliminated, and where the inspection is visual. For those criteria, a market-specific tolerance is set in the §IV Tolerances table.

The rot/decay criterion does **not appear in the §IV Tolerances table**. Its absence from the tolerance table is the standard's mechanism for specifying zero tolerance — it is not an oversight. UN/ECE standards list only criteria for which non-zero tolerances are permitted in §IV; criteria with zero tolerance are excluded from the table entirely.

The practical inspector interpretation: "free from decay" = no visible rot, no soft tissue breakdown, no fungal or bacterial lesions visible to the naked eye. A single instance of bacterial soft rot visible during inspection disqualifies the cucumber. Codex Alimentarius STAN 184-1993 mirrors this — freedom from decay listed as an absolute minimum requirement with no class-specific tolerance.

"Practically" acknowledges that invisible sub-surface microscopic decay cannot be detected by visual inspection. The standard governs what is visually detectable — it does not introduce a tolerance percentage for visible rot.

---

### Attack 5 — "If you can convert segmentation pixel area to cm² using the depth camera, why switch at all? Segmentation could work dimensionally too."

**Who asks this:** Dr. Woo Chaw Seng — the most technically precise challenge.

**Defense:**

In principle, yes — a segmentation pixel count can be converted to cm²: `defect_area_cm2 = defect_pixels × (mm_per_pixel)² / 100`. If the conversion is accurate, segmentation can reach cm².

Three reasons OBB is still the correct choice:

**1. Length is unavailable from segmentation.** The Class I threshold is expressed as a maximum *length* (3 cm), not area. A pixel mask gives area. Deriving length from a mask requires fitting a principal axis — either AABB (overestimates angled defects by up to 41%) or ellipse fitting (introduces error for irregular scar shapes). OBB returns the major axis directly as its primary measurement, with no fitting step needed.

**2. Area measurement accuracy is equivalent in both cases.** Both OBB area and pixel mask area are 2D projections of a 3D curved surface — neither is the true surface area without a 3D mesh reconstruction. On a cucumber with 3–5 cm diameter, the curvature introduces up to ~8% area underestimation for defects near the edges. This projection error is identical in both methods and unrelated to the choice between them. OBB's approximation (major × minor axis) is geometrically equivalent to the mask bounding area for typical scar shapes.

**3. For rots, segmentation's pixel precision is wasted.** The rot criterion is binary — any rot instance = Grade C, regardless of size. Segmentation computes a pixel-perfect rot boundary for a decision that only needs "is there a rot instance?" OBB instance count answers this directly. The additional computation of segmentation produces no measurement that has a standards basis.

The better question is: *"Why would segmentation have been the right choice for a dimension-graded criterion?"* It was not — which is exactly what the switch acknowledges.

---

### Attack 6 — "Why OBB and not a standard YOLO detection (axis-aligned bounding box)? OBB seems like unnecessary complexity."

**Who asks this:** Either panelist.

**Defense:**

For the rot criterion, axis-aligned detection is sufficient — presence/absence is binary and any bounding box shape delivers it.

For the scar criterion, the standard specifies maximum scar *length* in centimetres. Length is a directed measurement along the scar's primary axis. For a scratch at 45° to the image axes:
- True scar length: L mm
- AABB major diagonal: L × √2 ≈ 1.41L mm (41% overestimate)
- OBB major axis: L mm (exact)

At the Class I threshold of 30 mm: a scar that is truly 25 mm (should pass) would measure ~35 mm under AABB — incorrectly triggering the MAJOR threshold and a Grade B result instead of Grade A. This is not a marginal edge case — it is a systematic overestimation bias that accumulates across any cucumber whose scars are not perfectly horizontal or vertical on the image plane. Cucumbers are placed at arbitrary angles on a sorting tray. Their scratches run along or across the cucumber's long axis — rarely axis-aligned with the camera frame.

OBB is not added complexity. It is the geometric minimum required for accurate length measurement of elongated defects on elongated produce at arbitrary orientations.

---

### Attack 7 — "Why not a classifier? Golzar et al. got 94% accuracy. Isn't that simpler and proven?"

**Who asks this:** Dr. Woo Chaw Seng — classification background.

**Defense:**

Golzar's CNN-GAP produces a class label per image: "defective / curved / sound." A label answers *whether* a defect exists — it does not answer *how large* it is or *what type* it is.

FFV-26 does not grade cucumbers as "defective / not defective." It grades them against dimensional thresholds: Class I fails at 3 cm scar length, Class II fails at 4 cm² total area, all classes fail at any rot. A classifier cannot make the Grade B vs Grade C distinction — a cucumber with minor scars within Class II tolerance is Grade B, not Grade C. Golzar's label "defective" covers both and cannot distinguish them without additional geometric information.

Specifically:

**Golzar (2024):** 94.14% on three-class shape labels. Excellent accuracy — but the output is still a label. It cannot say "this scar is 22 mm, within the 30 mm Class I limit." OBB detection makes the same binary detection plus outputs the measurement. OBB strictly subsumes the classifier for the grading task.

**Mia et al. (2021):** 93.23% on binary disease presence. This is the correct tool for the rot criterion — where the standard is binary — and Mia's result confirms binary detection achieves high accuracy. But Mia cannot serve the scar criterion because MobileNetV2 at 93% outputs no spatial or dimensional information.

A classifier has no path to centimetres regardless of accuracy. OBB detection gives the dimensional measurement as its primary output. For a system grading against dimensional thresholds, detection is not more complex than classification — it is the minimum viable approach.

---

### Attack 8 — "280 images is not enough for a defect detection model, especially for small, irregular defects."

**Who asks this:** Dr. Woo Chaw Seng.

**Defense:**

The 70% NFR was set to account for this constraint — the 15-point gap below the cucumber segmentation NFR (85%) reflects the known performance penalty for small-object, sparse-occurrence detection tasks in agricultural literature.

FYP 2 mitigation strategies:
1. **Task-specific augmentation:** synthetic defect texture overlays, brightness/shadow variation, rotation.
2. **Transfer learning leverage:** YOLOv11-obb pretrained on COCO — defects share edge, texture, and shape features with many COCO objects.
3. **Model scale selection:** `yolo11n-obb` (nano) is less prone to overfitting on small datasets than larger variants.
4. **Additional collection** is an explicit FYP 2 milestone if 70% is not achieved at 280 images.

Literature precedents at comparable scale: Mia et al. (2021) achieved 93.23% MobileNetV2 accuracy starting from 525 original images across seven disease classes. Golzar et al. (2024) achieved 94.14% on 820 field-harvested cucumber images. Both confirm strong transfer learning results at this scale for agricultural defect tasks — my two-class (rot/scar) task has fewer classes and less visual diversity than either study.

---

### Attack 9 — "Tip defects are more acceptable under the standard. Your module treats the entire cucumber surface equally."

**Who asks this:** Domain knowledge challenge — either panelist.

**Defense:**

Correct — FFV-26 notes that tip conditions (flower end, stalk end) have different treatment in some market specifications. The current module does not implement this distinction. It is a documented limitation.

The architecture supports adding it: each OBB detection result carries a pixel-space bounding box position. A tip zone can be defined as OBBs whose centroid falls within the outermost 15% of the cucumber's skeleton endpoints. Detections in the tip zone would have a reduced grade impact (e.g., MINOR scars in tip zone remain Grade A eligible). This is a configuration parameter change, not a redesign.

The FYP 1 implementation is conservative: tip scars that should be Grade A eligible may be downgraded to Grade B. The system never promotes a cucumber above its correct grade — it only potentially rejects borderline tips stricter than the standard requires. For food safety, conservative rejection is preferred.
