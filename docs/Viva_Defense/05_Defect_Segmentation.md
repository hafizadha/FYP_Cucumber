# Defect Detection — YOLOv11-obb with Dimension-Based Severity Classification

---

## How It Works

Defect analysis detects and measures surface abnormalities — rots and scars — on each cucumber. It answers: "Are there rots present? If so, Grade C. Are there scars? If so, how long and how large — do they exceed the standard's dimensional tolerances?"

This approach corrects a category error in the original design: the initial plan computed a pixel-percentage (defect_pixels / cucumber_pixels) and compared it against 10% and 33% thresholds borrowed from the colour analysis. However, UN/ECE FFV-26's 1/10 and 1/3 surface fraction figures are **colour tolerances** (yellowing), not defect tolerances. For surface defects, the standard specifies **absolute dimensions** (scar length in cm, area in cm²) and **binary presence/absence** for rots. OBB detection directly provides these measurements; pixel-percentage did not.

### Defect Taxonomy

Two categories are defined, aligned with UN/ECE FFV-26 quality criteria:

| Category | Examples | Food Safety Impact | FFV-26 Tolerance |
|---|---|---|---|
| **Rots** | Bacterial soft rot, fungal disease, wet decay | **Critical** — pathogen risk | **Categorical reject** — "free from decay" required for all classes |
| **Scars** | Mechanical scratches, spine marks, handling abrasions | Cosmetic — affects appearance | Absolute length ≤ ~30mm (Class I) / area ≤ 4 cm² (Class II) |

### Model Architecture

**Model:** YOLOv11-obb (Oriented Bounding Box detection, same Ultralytics backbone as the cucumber segmentation model).

**Task:** Localise each defect instance within the cucumber ROI and return its class (rot/scar) and oriented bounding box. The OBB major axis gives defect **length**; OBB area gives approximate defect **extent** — both convertible to absolute units (mm, cm²) via the Astra depth camera's pixel-to-mm scale.

**Why OBB over standard AABB?** Cucumber defects (scratches, scars) are elongated and lie at arbitrary angles. An axis-aligned box around a 45° scratch overestimates its length by up to √2 (41% error). The OBB aligns with the defect's true orientation, giving the actual scratch length — the measurement the standard specifies.

### Severity Scoring

**Step 1 — Rot check (categorical, runs first):**
```
if rot_instances_count > 0:
    defect_category = SEVERE  → Grade C hard veto
    return
```

**Step 2 — Scar measurement (dimensional):**
```
scar_lengths_mm  = [obb.major_axis_px × px_to_mm for each scar OBB]
scar_areas_mm2   = [obb.area_px × px_to_mm² for each scar OBB]
max_scar_mm      = max(scar_lengths_mm)  # longest individual scar
total_scar_mm2   = sum(scar_areas_mm2)   # total affected area
```

| Category | Condition | Grade Impact | FFV-26 Basis |
|---|---|---|---|
| **NONE** | No defect instances detected | No impact | All classes: acceptable |
| **MINOR** | max_scar_mm ≤ 30 mm AND total_scar_mm2 ≤ 200 mm² | Grade B ceiling | Class I: "slight healed skin blemishes" — not materially affecting appearance |
| **MAJOR** | max_scar_mm ≤ 50 mm AND total_scar_mm2 ≤ 400 mm² (4 cm²) | Grade B ceiling | Class II: "total area of healed skin defects not exceeding 4 cm²" |
| **SEVERE** | Any scar > 50 mm OR total area > 400 mm² OR any rot detected | Grade C hard veto | Beyond Class II / categorical rot rejection |

**Calibration:** `mm = major_axis_px × (sensor_pixel_pitch × depth_m / focal_length_mm)` — computed per-frame from the Astra depth value at the cucumber centroid. If depth is unavailable, a conservative ratio-proxy is flagged as "uncalibrated."

### Current Status

- **Dataset target:** Defect images (rots and scars labelled with oriented bounding boxes).
- **Model training:** Scheduled for FYP 2.
- **Current pipeline state:** The defect analysis module runs with a **stub** that returns `DefectResult(category=NONE)`, allowing the rest of the pipeline (grading, dashboard) to operate during FYP 1.

---

## Justification for Using YOLOv11-obb with Dimensional Measurement

**1. The standard measures defects by absolute dimensions, not surface fractions.**
UN/ECE FFV-26 specifies scar tolerances as maximum length per scratch and maximum total area (≤ 4 cm² for Class II). It specifies rot as a categorical rejection criterion ("free from decay"). Neither is a surface fraction. The OBB major axis gives defect length in pixels → mm (via depth calibration), and OBB area gives defect area in mm² → cm². These are the quantities the standard specifies.

**2. Binary rot detection is the correct operationalization of the standard's rot rule.**
The previous pixel-percentage approach could score a cucumber with 8% rot coverage as MINOR (Grade B) — because 8% < 10% threshold. But the FFV-26 standard has no rot tolerance; any rot disqualifies the cucumber from all classes. Binary detection with "any rot → Grade C veto" is the faithful implementation.

**3. OBB is the correct geometry for elongated defects on elongated produce.**
Cucumbers are elongated objects that lie at arbitrary angles. Their scars are typically elongated in the same direction. OBB tightly wraps the defect along its true orientation — giving real-length measurements rather than axis-aligned overestimates.

**4. OBB detection is a less difficult task than segmentation, supporting the same NFR target.**
mAP@50 is computed using rotated-box IoU for OBB detection (same metric). Localising a defect to IoU ≥ 0.5 on a rotated box is easier than producing a pixel-accurate outline. The 70% NFR target becomes more achievable, not less, after the switch.

**5. Clement (2013) establishes the measurement-unit principle that justifies the switch.**
Clement's curvature method measures bending as a dimensional ratio (mm per 10 cm of length), directly operationalising the food standard's own language. The same principle applies to defects: since FFV-26 specifies defect tolerances in cm and cm², the defect measurement should produce cm and cm² — not a pixel-relative fraction. OBB major axis and area, calibrated via the Astra depth frame, give exactly those units. Pixel-percentage cannot be directly mapped to the standard's dimensional language without assuming a known cucumber size — an assumption not embedded in the original design.

**6. YOLO-based detection is validated for produce defect localisation.**
Paewboontra & Nimsuk (2024) compared YOLO-seg vs Mask R-CNN for two-class defect detection on rose apples. YOLO outperformed Mask R-CNN by +23.98% F1 for defect detection. YOLO's robustness to false positives from shiny surface textures is the primary practical advantage. YOLOv11-obb inherits this robustness with significantly improved backbone architecture.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Your defect model isn't trained. This is a core component of your system and it doesn't exist. Isn't this a fundamental gap?"

**Who asks this:** Either panelist — this is the most obvious attack point in the entire project.

> *"You presented a three-criteria grading system. One of the three criteria is not implemented. You have a stub that always returns 'no defects'. Your grades are therefore wrong for any defect-present cucumber. How is this a complete system?"*

**Defense:**

I want to distinguish between two things: the **architecture** and the **trained model**.

The architecture is complete: the defect module interface is defined, the weighted scoring logic is implemented, the grade fusion layer accepts defect results, and the dashboard visualises defect outputs. All of this was built and tested using mocked defect results.

The missing piece is the **trained model weights** — specifically, the YOLOv11-seg model trained on the defect dataset. This was deferred to FYP 2 for a specific, planned reason: the ~280-image dataset requires careful annotation quality review (rots vs scars are sometimes ambiguous, especially at the boundary between early-stage rot and deep scar). Rushing the training with poorly-labelled data would produce a model worse than no model.

The FYP 1 deliverable is explicitly scoped as a **proof-of-concept pipeline** demonstrating the architecture. The full trained three-criteria system is the FYP 2 deliverable. This scope is stated clearly in the system requirements.

---

### Attack 2 — "Why 2.0× weight for rots? Is this arbitrary? What is the scientific basis?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"You assigned a 2× weight to rots relative to scars. Why 2? Why not 3? Why not a data-driven weight learned from training? This seems arbitrary."*

**Defense:**

The 2.0× weight is **conservative and principled**, not arbitrary.

From the standard's perspective, rots represent food safety hazards (pathogens, mycotoxins) while scars are cosmetic defects. The standard implicitly treats these differently by listing rots under "tolerances for safety" and scars under "tolerances for appearance." A multiplicative weight operationalises this categorical difference.

The value 2.0 was chosen to be the minimum weight that causes a rot at half the visible percentage threshold of a scar to trigger the same severity category. It is a **lower bound** on rot severity — if anything, I am being lenient on rots.

You are right that a data-driven weight (e.g., learned from a dataset of human grader decisions) would be more principled. This is exactly the empirical calibration task planned for FYP 2. The 2.0 placeholder ensures the system does not under-penalise rots while we await proper calibration data.

---

### Attack 3 — "280 images is not enough for a defect segmentation model, especially for small, irregular defects."

**Who asks this:** Dr. Woo Chaw Seng.

> *"Small object detection and segmentation is notoriously difficult. You need a much larger dataset. Commercial defect detection systems are trained on tens of thousands of samples. How do you expect to hit 70% mAP with 280 images?"*

**Defense:**

The 70% NFR was set specifically to account for the small dataset constraint. The 15-point gap between the cucumber detection NFR (85%) and the defect detection NFR (70%) reflects the known performance penalty for small-object, sparse-occurrence tasks in agricultural literature.

Mitigation strategies planned for FYP 2 to maximise performance on the small dataset:

1. **Heavy augmentation specific to defect patterns:** rotation, brightness variation, synthetic defect texture overlays.
2. **Weak-label augmentation:** Using publicly available rotting vegetable datasets to supplement with transfer learning for the rot class.
3. **Model scale selection:** Training `yolo11n-seg` (nano, faster, less prone to overfitting on small datasets) vs the larger variants.

If 70% is not achievable with 280 images, the FYP 2 plan explicitly includes **additional data collection** as a milestone. This is acknowledged in the scope.

The literature provides directly relevant scale comparisons. Mia et al. (2021) achieved 93.23% MobileNetV2 accuracy on cucumber disease recognition starting from **525 original images** (expanded to 4,200 via augmentation) across seven disease classes — more classes and more visual diversity than my two-class (rot/scar) task. Golzar et al. (2024) trained CNN-GAP on just **820 field-harvested cucumber images** for three-class shape classification, achieving 94.14%. Both precedents confirm that well-designed transfer learning with heavy augmentation can achieve strong results at small dataset scales for agricultural defect/quality tasks. 280 images is a lean starting point, but not unprecedented for a binary segmentation problem.

---

### Attack 5 — "Why OBB? Why not keep segmentation for defects like you use for cucumber detection?"

**Who asks this:** Dr. Woo Chaw Seng or Dr. Narsimlu Kemsaram.

> *"You use YOLOv11-seg for cucumber detection because you need the mask downstream. Why not the same for defects? Wouldn't segmentation give you more information — both location and area?"*

**Defense:**

Segmentation gives more information than necessary, and crucially, **the wrong unit of information** for the criterion the standard specifies.

**The standard specifies defect tolerances in absolute dimensions, not surface fractions.**
UN/ECE FFV-26 specifies scar tolerance as "total length not exceeding 3 cm" (Class I) and "total area of healed skin defects not exceeding 4 cm²" (Class II). It specifies rot as a categorical rule: "free from decay" — no tolerance, no fraction, just presence/absence. Neither criterion is a surface fraction. A pixel mask converts to a fraction; it cannot directly give you "this scar is 28 mm long" without knowing the spatial scale. OBB major axis, calibrated via the Astra depth frame, gives that length directly.

**The cucumber segmentation mask is used for a different purpose.**
The cucumber-level mask serves colour analysis (HSV computed inside the cucumber boundary) and curvature (skeleton extraction on the binary mask). Both of these require knowledge of the exact cucumber boundary. Defect analysis does not: once the defect is localised, all I need from it is its dimensions and class. The measurement instrument should match what the criterion requires — this is the Clement Principle: measure in the unit the standard specifies.

**OBB vs AABB: orientation matters for elongated defects.**
Cucumber scars and scratches are typically elongated at arbitrary angles. An axis-aligned bounding box around a 45° scratch overestimates its major axis length by up to √2 (41% error). The OBB aligns with the defect's true orientation, giving the actual scratch length — the exact measurement FFV-26 tolerances are written against. A segmentation mask would require computing the skeleton or principal axis of the defect region to recover the same length — OBB provides it directly as its major axis.

**Paewboontra & Nimsuk (2024) validated YOLO-based detection for this task class.**
Their YOLO-seg vs Mask R-CNN comparison on rose apple defects showed YOLO exceeded Mask R-CNN by +23.98% F1, specifically citing robustness to false positives from shiny surface textures — the same challenge on cucumber skin. The architectural robustness benefit of YOLO is preserved in YOLOv11-obb; the switch from seg to obb is within the same model family, not a regression.

**One-liner:** *"Segmentation gives a pixel fraction — the standard specifies a centimetre length. OBB major axis gives the centimetre directly. The measurement instrument matches the standard's unit."*

---

### Attack 4 — "How do you handle defects at the cucumber's tips versus the body? Tips are more acceptable under the standard."

**Who asks this:** Domain knowledge challenge — either panelist.

> *"UN/ECE FFV-26 has different tolerances for tip defects versus body defects. A tip blemish is more acceptable than a body blemish of the same size. Your weighted percentage treats all pixels equally. Doesn't this violate the standard?"*

**Defense:**

This is a correct and nuanced reading of the standard. UN/ECE FFV-26 does note that tip conditions (flower end, stalk end) have separate treatment in some market specifications.

In the current FYP 1 implementation, this distinction is **not implemented** — the weighted percentage is computed over all cucumber pixels equally. This is a known simplification, documented as a limitation.

The architecture supports fixing this: the defect module already receives the full instance mask, which includes the spatial position of every pixel. Adding a "tip zone" (e.g., the 15% of pixels closest to each endpoint) that applies a reduced weight multiplier is a straightforward extension, not a redesign.

This enhancement is logged as a FYP 2 improvement item. The FYP 1 stance is: the current implementation is more conservative (stricter) than the standard requires for tip defects — it will incorrectly fail some cucumbers that should pass, but it will not incorrectly pass cucumbers that should fail. For food safety, false rejection is preferable to false acceptance.
