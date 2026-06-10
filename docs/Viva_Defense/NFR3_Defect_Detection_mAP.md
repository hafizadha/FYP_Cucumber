# NFR 3 — Defect Detection (YOLOv11-obb) mAP@50 ≥ 70%

---

## What This NFR Means

The YOLOv11-obb defect detection model must achieve a **mean Average Precision at IoU threshold 0.5 (mAP@50) of at least 70%** on the held-out test split, averaged across both defect classes (rots, scars).

This is a **two-class OBB detection task**: the model must correctly localise and classify both "rot" instances and "scar" instances on the cucumber surface using oriented bounding boxes. OBB detection was chosen over segmentation because UN/ECE FFV-26 specifies defect tolerances as absolute dimensions (scar length in cm, scar area in cm², and rot as a categorical presence/absence criterion) — OBB major axis directly provides defect length after depth-camera calibration.

For reference, a model that detects no defects at all (always predicts "background") achieves mAP@50 = 0% — there is no trivial baseline to beat here.

**Impact of the switch on NFR achievability:** OBB detection is a strictly easier task than pixel-level segmentation — the model must localise defects to IoU ≥ 0.5 on a rotated box, not produce a pixel-accurate outline. The same mAP@50 metric is used (rotated box IoU). Switching from segmentation to OBB detection makes the 70% target *more* achievable, not less. The deeper justification is standards-driven: UN/ECE FFV-26 specifies defect tolerances in absolute dimensions (cm, cm²) not surface fractions, so OBB detection is the correct operationalisation of the criterion — the NFR target now measures whether the model achieves the dimensional accuracy the standard requires.

---

## Why 70% Was Chosen (15 Points Lower Than NFR 2)

The 15-percentage-point gap between the cucumber segmentation NFR (85%) and the defect segmentation NFR (70%) reflects four compounding difficulty factors:

**1. Small objects are harder to detect.**
Cucumber defects (rots, scars) are typically 5–30 pixels in diameter on a 640×640 image. Small object detection accuracy is systematically lower than large object detection in all benchmarks — the COCO benchmark reports small-object mAP roughly 15–20 points below large-object mAP for equivalent models.

**2. Defects are visually ambiguous.**
The boundary between a deep scar and a shallow rot is not always clear even to humans. The same darkened patch on a cucumber surface might be classified as "scar" by one annotator and "rot" by another. This annotation noise propagates into lower achievable accuracy.

**3. Small training dataset.**
~280 images for a two-class model vs ~1,400 for the single-class cucumber model. The smaller dataset increases variance in the mAP estimate and limits the diversity of defect appearances the model can learn.

**4. Class imbalance.**
In practice, most cucumber images do not contain rots. Rots are relatively rare events. Class imbalance makes the minority class (rot) harder to learn, pulling down the average mAP.

**5. Published benchmark directly confirms the magnitude of the defect-detection performance gap.**
Paewboontra & Nimsuk (2024) compared YOLOv5-seg and Mask R-CNN for two-class produce defect segmentation (acceptable defects: scratches/scars; damaging defects: rots/bruising) on 917 rose apple images under controlled lighting — the closest published benchmark to this project. Their result: skin detection F1 reached **~1.0** with optimised anchors, while defect detection F1 reached only **0.51** — a ~50-point performance gap between detecting the fruit and detecting its surface defects. My 15-point gap between NFR 2 (85%) and NFR 3 (70%) is conservative relative to the 50-point gap this paper reports. The 70% target is ambitious, not lenient.

70% accounts for all five compounding factors. It is the minimum accuracy at which the defect module provides meaningful improvement over always-predicting-no-defects (0%) while being achievable under the constraints.

---

## Current Status

**Not yet measured — model training is pending.**

- Dataset collected: ~280 annotated defect images.
- Annotation quality review: In progress.
- Model training: Scheduled for FYP 2.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "70% mAP means 30% of defects are missed or misclassified. In a food safety context, missing a rot is dangerous. Why is 70% acceptable?"

**Who asks this:** Dr. Narsimlu Kemsaram (safety-critical systems).

> *"If your defect model misses 30% of rots, you are passing rotten cucumbers into Grade A or B bins. This is a food safety failure. Shouldn't the NFR be higher — 90%+ for rots specifically?"*

**Defense:**

The 70% is overall mAP averaged across both classes (rot and scar). For the **rot class specifically**, the grading logic provides an absolute safety guarantee beyond the model's detection accuracy: the veto rule is **binary and unconditional** — if the model detects any rot instance at all, the cucumber receives Grade C regardless of all other criteria. There is no threshold, no percentage, and no weight to cross. A missed rot is a model miss; a detected rot is an immediate reject with zero tolerance.

This is architecturally stronger than the previous weighted-percentage approach (old design: `rot_pixels × 2.0`) which could be fooled by a small rot staying below a percentage threshold. OBB detection with binary veto means **any detected rot = Grade C**, with no pathway to Grade B or A regardless of rot size.

The **veto logic also provides independent coverage**: a severely rotted cucumber typically also shows surface yellowing. A false negative in the defect module is partially backstopped by the colour module flagging the yellowing independently. These are separate, uncorrelated signals.

The honest answer is: 70% overall mAP is the minimum viable target for this dataset size and task difficulty. In a production deployment, the rot class would ideally have ≥85% recall. This is addressed in FYP 2 through:
1. **Per-class evaluation** — reporting rot mAP and scar mAP separately, with a higher individual recall target for rots (≥80%) vs scars (≥65%).
2. **Class-weighted training loss** — penalising missed rot detections more heavily during training.
3. **Conservative confidence threshold for rot** — lower detection threshold for the rot class to maximise recall at the cost of some precision. A false positive (healthy cucumber flagged as rotten) is economically wasteful but food-safe. A false negative is the dangerous failure mode.

---

### Attack 2 — "280 images is nowhere near enough for a small-object defect detection model. How did you arrive at this dataset size?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"Industrial defect detection systems use hundreds of thousands of training images. Even academic papers on agricultural defect detection use 1,000–5,000 images. Why are you attempting this with 280?"*

**Defense:**

The 280-image dataset is a FYP 1 collection target — it represents what was achievable within the project's timeline and resources. I acknowledge it is below the ideal size.

The FYP 2 plan addresses this through three strategies:

1. **Targeted data collection:** Partnering with local markets or farms to collect additional defect samples, focusing specifically on the rot class which is underrepresented.
2. **Synthetic augmentation:** Using copy-paste augmentation to generate additional training samples by pasting annotated defect patches onto clean cucumber backgrounds. This technique is validated in agricultural defect detection literature.
3. **Transfer from related domains:** The rot class visually resembles fungal lesions on other produce (tomato blight, pepper anthracnose). Pre-training on related defect datasets before fine-tuning on cucumber-specific data could boost early-stage learning from the small dataset.

If 70% is not achievable with 280 images and these augmentation strategies, the evaluation will honestly report the achieved mAP and discuss the gap. An honest 60% mAP with a clear improvement plan is more academically valuable than claiming 70% without sufficient evidence.

---

### Attack 3 — "How did you annotate your 280-image defect dataset? What is the inter-annotator agreement? Noisy labels will ruin the model."

**Who asks this:** Dr. Woo Chaw Seng (ML training data quality).

> *"Defect boundary annotation is subjective. If you annotated the dataset alone, there is no way to measure annotation quality. Your model could be learning your personal biases, not actual defect features."*

**Defense:**

The annotation was done by a single annotator (myself) using a pixel-level annotation tool (Roboflow or CVAT). I acknowledge this is a limitation: single-annotator datasets cannot report inter-annotator agreement.

Two quality controls were applied:
1. **Annotation protocol:** A written set of decision rules was created before annotation (e.g., "a dark patch ≥ 5 mm diameter with soft texture = rot; surface scratch without depth = scar") to minimise within-annotator inconsistency.
2. **Review pass:** After initial annotation, a second review pass was conducted 1–2 weeks later to catch obvious inconsistencies — cases where the same visual pattern was labelled differently on first vs second viewing.

The FYP 2 plan includes a second annotator (a lab-mate or supervisor) to annotate a 20% random sample of the dataset, providing an inter-annotator agreement statistic (Cohen's kappa). Disagreements are resolved by the annotation protocol, not by deleting the ambiguous cases.

---

### Attack 4 — "The defect module is a stub. You haven't validated that even the architecture works. How can you set an NFR for a component that doesn't exist yet?"

**Who asks this:** Either panelist.

> *"Setting NFR 3 to 70% for a module you haven't implemented is aspirational, not engineering. You don't know if 70% is achievable or trivial with your setup."*

**Defense:**

NFRs are set during the **requirements phase**, before implementation — that is their purpose. The 70% target is derived from published benchmarks for comparable small-object agricultural defect detection tasks, not from my own experimental results (which don't exist yet). This is exactly how requirements engineering works: derive targets from literature and domain constraints, then validate against them in the testing phase.

The architecture for the defect module — YOLOv11-seg with weighted severity scoring — is validated by proxy: the same architecture (YOLOv11-seg) achieved mAP@50 = 0.953 on the cucumber detection task. The architecture works; the question is whether it achieves 70% on the harder defect detection problem with the smaller dataset.

The 70% target is derived from published literature, not guesswork. Paewboontra & Nimsuk (2024) provide the closest published benchmark: two-class produce defect segmentation (acceptable/damaging) on 917 images under controlled lighting using YOLOv5-seg. After anchor optimisation, their best defect F1 was **0.51** with Mask R-CNN, and **YOLOv5 exceeded that by 23.98%**. Setting NFR 3 at 70% targets performance above this published benchmark — achievable because YOLOv11 has improved substantially over YOLOv5, and my two-class taxonomy (rot/scar) is simpler than their multi-type "acceptable vs damaging" split across multiple defect morphologies.

The FYP 1 deliverable is: defined NFR + justified target + implemented architecture (stub) + planned validation methodology. The FYP 2 deliverable is: trained model + measured mAP + comparison against NFR. This two-phase structure is intentional.

---

### Attack 5 — "Your original NFR for defect segmentation was 0.75. You lowered it to 0.70. Why did you revise the target downward?"

**Who asks this:** Either panelist — this is the most pointed NFR challenge.

> *"Revising a target downward before you've even trained the model looks like you pre-emptively lowered the bar because you were worried you couldn't meet it. Justify the revision."*

**Defense:**

The revision from 0.75 to 0.70 was driven by a more rigorous engagement with the literature benchmark — specifically Paewboontra & Nimsuk (2024), the most structurally analogous published result I found. The revision reflects **evidence, not lowered ambition**.

The initial 0.75 target assumed a 10-point gap from NFR-2 (0.85 → 0.75), based on the general intuition that defect detection is harder than whole-cucumber detection. After reviewing Paewboontra, the actual performance gap is far larger:

| Task | Paewboontra & Nimsuk (2024) result |
|---|---|
| Whole-fruit (skin) detection | F1 ≈ **1.0** (optimised anchors) |
| Defect detection — same model, same dataset (917 images) | F1 ≈ **0.51** (Mask R-CNN) → ~0.63 with YOLOv5-seg (+23.98%) |
| Observed gap | **~37–50 percentage points** |

This benchmark used 917 images — **3.3× larger than my ~280-image dataset**. If the closest published result on 3× more data achieves only ~0.63 F1, setting NFR-3 at 0.75 would require performing substantially better than the literature, on substantially less data, with no evidence that it is achievable. That would not be engineering — it would be an unfounded aspiration.

**Why 0.70 and not lower?**
- 0.70 is above the ~0.63 F1 achieved by YOLOv5-seg in Paewboontra, so it still requires real improvement and is not a trivially safe floor.
- YOLOv11 incorporates architectural advances specifically relevant to this task: Liu et al. (2025) demonstrated Deformable Convolutions (DCN) and a P2 small-target detection head that directly address the irregular, small-footprint lesion shapes that caused Paewboontra's low defect F1. Outperforming the YOLOv5-seg baseline is a reasonable expectation with YOLOv11.
- The 15-point gap between NFR-2 (85%) and NFR-3 (70%) is **conservative relative to the 37–50-point gap shown in the literature**. If anything, 0.70 is an optimistic target given the evidence — it is ambitious, not lenient.

**One-liner:** *"0.75 assumed a 10-point gap. Paewboontra shows a 50-point gap on 3× more data. 0.75 had no empirical basis; 0.70 is above the closest published benchmark and still requires real improvement from YOLOv11."*

---

### Attack 6 — "Why mAP@50 for OBB detection? How is rotated-box IoU computed — and is it a harder or easier metric than standard axis-aligned IoU?"

**Who asks this:** Dr. Woo Chaw Seng — metric precision.

> *"Standard YOLO detection uses axis-aligned IoU. You switched to OBB which uses rotated-box IoU. Is mAP@50 still comparable across the two? Could you be inflating your results by choosing a metric that favours OBB?"*

**Defense:**

mAP@50 is the same metric in both cases — the only change is the IoU computation function. For OBB detection, IoU is computed between two oriented bounding boxes using their intersection area divided by their union area, where both boxes can have arbitrary rotation angles.

**Is rotated IoU harder or easier than axis-aligned IoU at the 0.5 threshold?**
For objects that are NOT axis-aligned (which describes most cucumber scars lying at arbitrary angles), rotated IoU is **easier to satisfy at IoU=0.5** than axis-aligned IoU. An axis-aligned box around a 45° scar must expand to cover the scar's diagonal extent — making the predicted box much larger than the ground-truth. Even a correctly predicted scar bounding box would have low axis-aligned IoU because the predicted box and ground-truth box share only the scar's footprint but each extends to different quadrants. An OBB predicted to the correct angle produces high rotated IoU for the same detection quality. Switching from axis-aligned to OBB for elongated, angled defects makes the detection task easier — which is part of why OBB was chosen and why the 70% target remains achievable.

**Why mAP@50 over F1 score or per-class precision/recall?**
mAP@50 integrates precision across all confidence thresholds — it evaluates the model's detector quality independent of threshold choice. F1 score is threshold-dependent (it is mAP@50 evaluated at one specific confidence). Since the rot detection threshold will be tuned in FYP 2 (lower threshold for higher rot recall), reporting mAP@50 gives a threshold-independent quality measure that remains comparable across threshold tuning runs. F1 at a single threshold would change every time the threshold is adjusted.

**Is mAP@50 comparable to Liu et al. (2025)?**
Liu et al. (2025) reported 93.8% mAP@50 for YOLOv11-based cucumber disease detection using standard (axis-aligned) bounding boxes. Direct numerical comparison against my OBB mAP@50 is not valid — different IoU computation, different task difficulty. The comparison is qualitative: both use the YOLO family, both use agricultural produce, and both use the same evaluation framework (Ultralytics mAP@50 from the `val()` method). The benchmark establishes that YOLOv11 is capable of high mAP on this task class; it does not set a floor I must beat.

**One-liner:** *"Rotated IoU makes mAP@50 easier to satisfy for angled defects than axis-aligned IoU — which is part of why OBB was the correct choice. mAP@50 remains threshold-independent and comparable within the Ultralytics ecosystem."*
