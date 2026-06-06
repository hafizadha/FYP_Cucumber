# Literature Review Index

This is the entry point for all research papers in this folder. Read this first to identify the most relevant paper before opening any file. Papers support the FYP cucumber CV pipeline: segmentation → curvature analysis → HSV color grading → defect detection → rule-based grade fusion.

---

## Quick Lookup by Topic

| Topic | File | One-line summary |
|---|---|---|
| Cucumber grading — mass/size/weight | `Machine Vision-Based.md` | MassNet CNN predicts cucumber mass from top-view RGB; 93% grading efficiency at 60 pcs/min |
| Cucumber grading — curvature/shape | `Active contour.md` | Snake algorithm classifies cucumbers by curvature+length; 99% accuracy, outperforms ellipsoid method |
| Cucumber grading — defect/curve/sound | `Deep CNN Model.md` | CNN-GAP (94.14%) classifies cucumbers into straight/curved/defective; shows GAP beats fully-connected |
| Cucumber disease — lightweight YOLO | `Deep learning.md` | YOLO-Cucumber (YOLOv11n-based) detects 4 diseases; 93.8% mAP@50 at 218 FPS with DCN+pruning |
| Cucumber disease — ML vs transfer learning | `Disease recognition.md` | Compares RF (89.93%) vs MobileNetV2 (93.23%) for 6 cucumber diseases; k-means + GLCM features |
| Color analysis for produce ripeness | `CIELAB and HSV.md` | LDA + CIELAB + HSV classifies 6 tomato ripeness stages at 88.19% accuracy |
| Curvature metrics — mathematical reference | `RMS.md` | Compares tortuosity metrics (RMS, absolute curvature, tortuosity index) on 127 coronary arteries; average absolute-curvature is best |
| Produce defect segmentation — YOLO vs Mask R-CNN | `Defect Segmentation.md` | YOLOv5-seg beats Mask R-CNN by +23.98% F1 on rose apple defects; defect F1=0.51 vs skin F1=1.0 shows defect detection is ~50pts harder |

---

## Papers Grouped by Pipeline Module

### Curvature Analysis
- **`Active contour.md`** — Primary reference. Active contour ("snake") algorithm iteratively refines cucumber's central axis to measure curvature relative to length. Directly matches European grading regulation (UE, 1998): <10mm/10cm = Class Extra/I, <20mm/10cm = Class II, >20mm/10cm = Class III. Error rate 1% vs 16% for ellipsoid baseline.
- **`RMS.md`** — Mathematical/methodological reference for curvature metrics. Not about cucumbers — it's a vascular study — but defines and compares tortuosity index, average absolute-curvature, RMS-curvature, and average-squared-derivative-curvature. Use this when justifying which curvature formula to use in the pipeline.

### Color / HSV Grading
- **`CIELAB and HSV.md`** — Reference for HSV-based color classification. Pipeline: RGB → CIELAB → thresholding segmentation → HSV feature extraction → LDA classifier. Achieves 88.19% on 6 tomato ripeness classes. Demonstrates that HSV hue/saturation alone (without deep learning) can classify produce ripeness.

### Defect Detection / Deep Learning
- **`Deep learning.md`** — Most recent (2025). YOLO-Cucumber modifies YOLOv11n with: (1) Deformable Convolutions for irregular lesions, (2) P2 small-target detection layer replacing P5, (3) Target-aware Loss for class imbalance, (4) Channel pruning via Batch Norm. Covers: Anthracnose, Bacterial Wilt, Pythium Fruit Rot, Downy Mildew, Healthy. Dataset: 4740 images, 8:1:1 split.
- **`Defect Segmentation.md`** — Architecture comparison paper (Paewboontra & Nimsuk, 2024, IEEE Access). Compares YOLOv5-seg vs Mask R-CNN for two-class produce defect segmentation (acceptable defects: scratches/scars; damaging defects: rots/bruising) on 917 rose apple images under controlled lighting. **Critical finding:** skin detection F1 ≈ 1.0 but defect detection F1 = 0.51 — a ~50-point performance gap confirming defect detection is systematically harder than object detection. YOLOv5 beats Mask R-CNN by +23.98% F1 on defects while being 1.89× smaller and 1.49× faster. Directly benchmarks the same two-class taxonomy and YOLO architecture used in this project. Use this to justify both the NFR3 target (70%) and YOLO over Mask R-CNN.
- **`Disease recognition.md`** — Baseline comparison paper. Traditional ML pipeline: k-means segmentation → GLCM texture + statistical features → RF/IBk/KStar classifiers. Also tests InceptionV3, MobileNetV2, VGG16. MobileNetV2 wins at 93.23%. Good source for comparing traditional ML vs transfer learning approaches.

### Mass / Size Grading
- **`Machine Vision-Based.md`** — System-level paper. Designs a full physical grader (fixed-tray mechanism, PLC control, electromagnet actuators) + MassNet (alternating Conv + CSPC layers) for mass prediction from top-view RGB. MAPE 3.9%, RMSE 6.7g. Relevant if justifying end-to-end grading system design.

### CNN Architecture Optimization
- **`Deep CNN Model.md`** — Demonstrates CNN-GAP (Global Average Pooling) outperforms CNN-FCL and InceptionResNetV2 for 3-class cucumber classification (sound/curved/defective). Key insight: GAP reduces parameters and prevents overfitting better than a flatten+dense layer. 820 images, field-harvested cucumbers.

---

## Key Metrics at a Glance

| Paper | Method | Best Accuracy / mAP |
|---|---|---|
| Machine Vision-Based | MassNet (CNN-CSPC) | MAPE 3.9%, grading efficiency 93% |
| Active Contour | Snake algorithm | 99% classification accuracy |
| Deep CNN Model | CNN-GAP | 94.14% (3-class) |
| Deep Learning (YOLO) | YOLO-Cucumber (YOLOv11n) | 93.8% mAP@50 |
| Disease Recognition | MobileNetV2 | 93.23% |
| CIELAB and HSV | LDA | 88.19% |
| RMS | CFD + curvature metrics | R² = 0.196–0.232 (curvature vs TAWSS) |
| Defect Segmentation | YOLOv5-seg (vs Mask R-CNN) | Defect F1 = 0.51, skin F1 = 1.0; YOLOv5 +23.98% F1 over Mask R-CNN on defects |

---

## Notes

- **RMS.md** is the only paper not about agricultural produce; it is included for its mathematical treatment of curvature metrics, which are directly applicable to cucumber axis curvature measurement.
- **CIELAB and HSV.md** uses tomatoes, not cucumbers, but the HSV pipeline maps directly to cucumber ripeness/color grading in this project.
- For YOLOv11 background, `Deep learning.md` is the most current reference (2025) and uses YOLOv11n as its baseline.
- **`Defect Segmentation.md`** is the primary benchmark reference for NFR3. Its ~50-point gap between skin detection F1 (1.0) and defect detection F1 (0.51) directly justifies why NFR3 (70%) is set 15 points below NFR2 (85%).
