# Defect Segmentation — YOLOv11-seg with Weighted Severity Classification

---

## How It Works

Defect analysis detects and quantifies surface abnormalities — rots and scars — on each cucumber. It answers: "What fraction of the surface is damaged, and how severe is that damage?"

### Defect Taxonomy

Two categories are defined, aligned with UN/ECE FFV-26 quality criteria:

| Category | Examples | Food Safety Impact | Weight |
|---|---|---|---|
| **Rots** | Bacterial soft rot, fungal disease, wet decay | **Critical** — pathogen risk | **2.0×** |
| **Scars** | Mechanical scratches, spine marks, handling abrasions | Cosmetic — affects appearance | **1.0×** |

### Model Architecture

**Model:** YOLOv11-seg (same architecture as the cucumber segmentation model, for consistency and code reuse).

**Task:** Pixel-level segmentation of defect regions within the cucumber mask. Each detected defect instance is labelled as either "rot" or "scar".

### Severity Scoring

For each cucumber, a **weighted defect percentage** is computed:

```
weighted_defect_pct = (rot_pixels × 2.0 + scar_pixels × 1.0) / total_cucumber_pixels × 100
```

This is mapped to a severity category:

| Category | Condition | Grade Impact |
|---|---|---|
| **NONE** | weighted_defect_pct < 1% | No impact |
| **MINOR** | 1% ≤ pct < 10% | Grade B at most |
| **MAJOR** | 10% ≤ pct < 33% | Grade C (veto) |
| **SEVERE** | pct ≥ 33% | Grade C (veto) |

**UN/ECE FFV-26 alignment:**
- Class I: defects not exceeding 1/10 surface (≈ 10% threshold)
- Class II: defects not exceeding 1/3 surface (≈ 33% threshold)
- Beyond Class II → reject

### Current Status

- **Dataset collected:** ~280 annotated defect images (rots and scars labelled at pixel level).
- **Model training:** Pending — dataset requires additional annotation review and class-balance verification before training begins.
- **Current pipeline state:** The defect analysis module runs with a **stub** that returns `DefectResult(category=NONE, weighted_pct=0.0)`, allowing the rest of the pipeline (grading, dashboard) to operate during FYP 1.

---

## Justification for Using YOLOv11-seg with Weighted Classification

**1. Defects are spatially localised — segmentation is required.**
A classification model (outputs a single label per image) cannot tell you *where* the defect is or *how much* surface area it covers. The international standard grades by surface fraction — you need pixel-level detection to measure that fraction. Segmentation is the only approach that provides this.

**2. Weighted scoring reflects food safety priorities.**
A cucumber with 5% rot-affected surface is more dangerous than one with 15% scar coverage. Treating rots and scars equally would undergrade rot-affected cucumbers. The 2.0× rot weight ensures rots trigger severity thresholds at half the pixel coverage of scars — matching the standard's implicit prioritisation of food-safety defects over cosmetic ones.

**3. Using the same model family (YOLOv11-seg) minimises engineering complexity.**
Running two YOLOv11-seg models (cucumber detection + defect detection) in sequence uses the same inference library, the same mask post-processing pipeline, and the same visualisation code. A different architecture (e.g., U-Net for segmentation) would require a separate training framework, a different inference API, and separate mask handling code — all adding complexity without improving grading accuracy for this use case.

**4. Small dataset — deep learning is still appropriate.**
Even with ~280 images, transfer learning from COCO-pretrained weights is viable for a two-class segmentation task. The 70% NFR target (vs 85% for cucumber detection) reflects the anticipated difficulty of small-object, sparse-occurrence detection with a small training set.

**5. Peer-reviewed benchmarks validate YOLO-based instance segmentation as the correct architecture for produce defect detection.**
Liu et al. (2025) demonstrated YOLOv11-seg detecting five cucumber disease classes at **93.8% mAP@50**, with Deformable Convolutions and a P2 small-target layer addressing irregular, small-footprint lesion patterns — the same challenge I face.

Paewboontra & Nimsuk (2024) provide a direct architecture comparison: YOLOv5-seg vs Mask R-CNN on two-class produce defect segmentation (acceptable: scratches/scars; damaging: rots/bruising) on 917 rose apple images — a task structurally identical to mine. YOLOv5 **outperformed Mask R-CNN by +23.98% F1 on defect detection** while being 1.89× smaller and 1.49× faster. Mask R-CNN suffered from high false positives because it was too sensitive to surface texture and lighting artefacts resembling defects — exactly the challenge with shiny produce surfaces. YOLO's robustness to these false positives is the primary reason to prefer it over Mask R-CNN for defect segmentation on produce.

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

### Attack 5 — "Why segmentation? Why not use a standard object detector (bounding boxes) for defects?"

**Who asks this:** Dr. Woo Chaw Seng or Dr. Narsimlu Kemsaram.

> *"Object detection is faster, simpler, and has more mature tooling — YOLOv11-detect instead of YOLOv11-seg. Why use the heavier segmentation variant just for defects?"*

**Defense:**

Because bounding boxes cannot measure surface area, and surface area is exactly what the food standard requires.

**The food standard speaks in percentages, not bounding boxes.**
UN/ECE FFV-26 specifies "Class II allows defects covering ≤ 1/3 of the cucumber surface." A bounding-box detector tells me a defect exists at a location. It cannot tell me what fraction of the cucumber surface it occupies — the bounding-box area is always larger than the defect area because it encloses surrounding healthy skin. Only a pixel mask lets me compute `defect_pixels / cucumber_pixels` as a true surface percentage.

**Bounding boxes inflate defect severity.**
A bounding box around a small rot spot on a curved cucumber surface may be 3–5× the area of the actual rot. If I used box area as a proxy for defect area, I would over-reject Grade A cucumbers — incorrectly downgrading them for defect coverage they don't have. Pixel-level masks avoid this entirely.

**The same logic applies upstream.**
The cucumber segmentation model also uses YOLOv11-seg rather than YOLOv11-detect for the same reason: the mask is required downstream for curvature (skeleton extraction needs an exact binary mask) and colour (HSV percentages must be computed inside the cucumber boundary, excluding tray background). Detection gives a box; the analysis pipeline needs a mask. Segmentation is not optional overhead — it is the measurement instrument.

**Liu et al. (2025) and Paewboontra & Nimsuk (2024) made the same choice.**
Liu et al. used YOLOv11-seg (not detect) for cucumber disease analysis because irregular lesion shapes needed pixel-level delineation — a bounding box around a disease spot includes healthy tissue, distorting severity estimates. Paewboontra & Nimsuk used YOLO-seg for rose apple defect analysis specifically because the downstream metric was defect fraction of surface area — structurally identical to my task.

**One-liner:** *"Detection gives a box. The standard requires a percentage. Only segmentation lets me compute 'this rot covers 8% of the surface — Grade B threshold is 10% — passes.' A box cannot do that."*

---

### Attack 4 — "How do you handle defects at the cucumber's tips versus the body? Tips are more acceptable under the standard."

**Who asks this:** Domain knowledge challenge — either panelist.

> *"UN/ECE FFV-26 has different tolerances for tip defects versus body defects. A tip blemish is more acceptable than a body blemish of the same size. Your weighted percentage treats all pixels equally. Doesn't this violate the standard?"*

**Defense:**

This is a correct and nuanced reading of the standard. UN/ECE FFV-26 does note that tip conditions (flower end, stalk end) have separate treatment in some market specifications.

In the current FYP 1 implementation, this distinction is **not implemented** — the weighted percentage is computed over all cucumber pixels equally. This is a known simplification, documented as a limitation.

The architecture supports fixing this: the defect module already receives the full instance mask, which includes the spatial position of every pixel. Adding a "tip zone" (e.g., the 15% of pixels closest to each endpoint) that applies a reduced weight multiplier is a straightforward extension, not a redesign.

This enhancement is logged as a FYP 2 improvement item. The FYP 1 stance is: the current implementation is more conservative (stricter) than the standard requires for tip defects — it will incorrectly fail some cucumbers that should pass, but it will not incorrectly pass cucumbers that should fail. For food safety, false rejection is preferable to false acceptance.
