# NFR 2 — Cucumber Segmentation mAP@50 ≥ 85%

---

## What This NFR Means

The YOLOv11-seg cucumber detection model must achieve a **mean Average Precision at IoU threshold 0.5 (mAP@50) of at least 85%** on the held-out test split.

### What is mAP@50?

**mAP@50** is the standard evaluation metric for object detection and segmentation tasks.

**Step by step:**
1. **IoU (Intersection over Union):** For each predicted mask, compute `IoU = area(predicted ∩ ground_truth) / area(predicted ∪ ground_truth)`. A prediction is a "true positive" if IoU ≥ 0.5.
2. **Precision-Recall curve:** At varying confidence thresholds, compute precision and recall across all detections.
3. **Average Precision (AP):** The area under the precision-recall curve for one class.
4. **mAP:** The mean of AP across all classes. For a single-class task (cucumbers only), mAP = AP.

An mAP@50 of 0.85 means: across the test set, 85% of ground-truth cucumber instances are correctly detected with their masks covering at least 50% of the ground-truth region.

---

## Why 85% Was Chosen

**85% is the minimum acceptable for this pipeline's downstream dependency.**

The segmentation model is not the end product — it is the **input supplier** for all three analysis modules. Every subsequent calculation (curvature ratio, colour percentage, defect detection) is computed on the segmented mask. If the mask is wrong:
- Curvature skeleton is corrupted.
- Colour percentage is diluted by background pixels.
- Defect coverage is underestimated.

A lower mAP (e.g., 70%) would propagate errors into all three grading criteria. The 85% floor ensures the masks are reliable enough that downstream analysis errors are dominated by the analysis algorithms, not by segmentation noise.

**Literature benchmark:** Agricultural object detection papers (tomato, strawberry, apple sorting) typically report mAP@50 in the 85–95% range using YOLO-family models with similar dataset sizes. 85% is the lower bound of published results for comparable single-class agricultural tasks.

**Achieved: mAP@50 = 0.953 — exceeds the 85% NFR by 10.3 percentage points.**

---

## Current Status

**ACHIEVED and VALIDATED.**

- Training: Lighting AI, COCO-pretrained YOLOv11s-seg, ~1,400 images (70/20/10 split).
- Test set mAP@50: **0.953**.
- No signs of overfitting: training and validation loss curves converge without divergence.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "mAP@50 uses a 50% IoU threshold. That is too lenient. Commercial systems use mAP@75 or mAP@50:95. Your metric choice makes the result look better than it is."

**Who asks this:** Dr. Woo Chaw Seng (computer vision metric familiarity).

> *"mAP@50 is the easy metric. At IoU=0.5, you only need half the mask to be correct. A mask that covers the wrong half of a cucumber still counts as a true positive. For pixel-level analysis, you need mAP@75 at minimum."*

**Defense:**

This is a valid concern for applications requiring pixel-perfect segmentation — for example, counting cells in a microscopy image. For this application, the situation is different.

The downstream analyses operate on **summary statistics over the mask** (mean colour percentage, skeleton endpoint positions, defect fraction). A slightly imprecise mask boundary — which is exactly what IoU=0.5 allows — has minimal impact on these aggregated measures. Whether the mask includes or excludes 10 pixels at the cucumber's edge changes the colour percentage by less than 0.1% on a 500-pixel-wide cucumber.

Furthermore, the practical constraint is: **mask quality sufficient for reliable analysis**. The relevant question is "does the mask cover the cucumber's body?" not "does the mask boundary exactly follow the skin-background interface?" At IoU=0.5, the mask covers >50% of the cucumber — more than sufficient for curvature skeleton extraction and colour averaging.

If I were conducting cell-level defect localisation (e.g., measuring defect size in square millimetres), mAP@75 would be the appropriate metric. For this use case, mAP@50 is the correct choice, and it aligns with how agricultural computer vision papers benchmark segmentation tasks.

---

### Attack 2 — "0.953 mAP sounds impressive but your test set has only ~140 images (10% of 1,400). This is not enough to give a statistically reliable result."

**Who asks this:** Either panelist.

> *"140 test images. With such a small test set, the mAP estimate has high variance. A different random seed for the train/test split could give you 0.87 or 0.99. Your number means very little statistically."*

**Defense:**

This is a fair statistical concern. 140 test images does give a confidence interval around the mAP estimate.

To partially address this, the training was run with Ultralytics' default stratified split, and the test images span diverse conditions in the dataset (different lighting, angles, cucumber varieties). If the test set were biased toward easy examples, the mAP would be high — but the validation mAP (measured on the 20% validation split, ~280 images) also converged to ~0.94, consistent with the test result.

I acknowledge that cross-validation on the full dataset would give a more statistically robust estimate. This is a FYP 2 improvement: 5-fold cross-validation to produce a mean ± standard deviation mAP estimate. The current result (0.953) is a single-split estimate, which is standard for FYP projects with constrained compute resources.

The key point is: even with statistical uncertainty, the result is so far above the 85% NFR that the system clearly satisfies the requirement with high confidence.

---

### Attack 3 — "Your segmentation model was trained and tested in a lab setting. How do you know it will work on real market cucumbers?"

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"Your dataset includes Roboflow images and Mendeley images, but these may not represent the real cucumbers at Pasar Tani or Pasar Borong. Market cucumbers have mud, bruises, tied in bundles. Your model might fail completely."*

**Defense:**

The dataset was assembled from multiple sources specifically to include diverse conditions — the Roboflow agricultural datasets include field-harvested cucumbers at varying cleanliness levels, and self-collected images include market-condition samples.

However, I accept the deployment gap concern. The FYP 1 system is scoped to a **controlled sorting tray in a laboratory** — not a wet market floor. Commercial sorting facilities also use controlled environments (conveyor belts, fixed lighting, pre-washed produce) precisely because uncontrolled environments introduce variability that any vision system struggles with.

The honest statement is: the model has been validated on a diverse dataset, but its performance in a specific real market deployment would require fine-tuning on locally collected images. This is standard practice in applied ML — a model trained on a diverse base dataset is adapted ("domain-adapted") to the specific deployment environment. This adaptation is a FYP 2 task if real-world deployment testing is in scope.

---

### Attack 4 — "Why not use mAP@50:95? It gives a more complete picture of segmentation quality."

**Who asks this:** Dr. Woo Chaw Seng.

> *"COCO uses mAP@50:95 as its primary metric — the mean over IoU thresholds from 0.5 to 0.95 in steps of 0.05. This is the gold standard. Why did you choose the easier metric?"*

**Defense:**

mAP@50:95 is the gold standard when you need to benchmark across multiple IoU thresholds — it penalises models that barely exceed 0.5 IoU while rewarding tight, precise boundaries.

For this system's purpose, the relevant question is: "does the mask reliably cover the cucumber body for downstream analysis?" — which is answered by mAP@50. The tighter IoU thresholds in the @50:95 range (0.75, 0.85, 0.95) measure boundary precision to the pixel level, which is not required for the summary statistics the pipeline computes.

That said, Ultralytics' training output does report both mAP@50 and mAP@50:95. If the panelists want the mAP@50:95 figure, it is available from the training run. The 0.953 figure I report is mAP@50; the mAP@50:95 would be somewhat lower (typically ~0.65–0.75 for comparable agricultural models), which I am transparent about.
