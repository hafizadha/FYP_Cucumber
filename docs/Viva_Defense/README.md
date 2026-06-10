# Viva Defense Materials

Defense preparation for FYP 1 viva. Each file covers one methodology or NFR: how it works, why it was chosen, and simulated panelist attacks with strong responses.

---

## Methodology Files

| File | Topic |
|---|---|
| [01_Waterfall_Methodology.md](01_Waterfall_Methodology.md) | Sequential development model; phase-gate structure; justification over Agile |
| [02_Transfer_Learning_YOLOv11.md](02_Transfer_Learning_YOLOv11.md) | YOLOv11-seg architecture; transfer learning; augmentation; why not Mask R-CNN |
| [03_Curvature_Analysis.md](03_Curvature_Analysis.md) | Skeleton-and-chord RMS deviation; scale invariance; why not polynomial fitting |
| [04_HSV_Color_Analysis.md](04_HSV_Color_Analysis.md) | Adaptive two-zone gating; why HSV over RGB and CIELAB; glare rejection |
| [05_Defect_Detection.md](05_Defect_Detection.md) | YOLOv11-obb OBB detection; dimensional severity scoring; switch defense; stub status |
| [06_Rule_Based_Grade_Fusion.md](06_Rule_Based_Grade_Fusion.md) | Veto logic; why not ML fusion; conservative failure modes |

## NFR Files

| File | NFR | Target | Status |
|---|---|---|---|
| [NFR1_Grading_Accuracy.md](NFR1_Grading_Accuracy.md) | Overall grading accuracy vs human | ≥ 80% | FYP 2 milestone |
| [NFR2_Cucumber_Segmentation_mAP.md](NFR2_Cucumber_Segmentation_mAP.md) | Cucumber segmentation mAP@50 | ≥ 85% | **ACHIEVED: 0.953** |
| [NFR3_Defect_Detection_mAP.md](NFR3_Defect_Detection_mAP.md) | Defect OBB detection mAP@50 | ≥ 70% | FYP 2 milestone |
| [NFR4_Cycle_Time.md](NFR4_Cycle_Time.md) | End-to-end cycle time | ≤ 15 s | FYP 2 milestone |

## Planning File

| File | Purpose |
|---|---|
| [FYP2_Next_Steps.md](FYP2_Next_Steps.md) | Prioritised improvement plan for FYP 2 with milestones and technical debt |

---

## Panelist Reference

| Panelist | Known Expertise | Most Likely Attack Area |
|---|---|---|
| **Dr. Woo Chaw Seng** | Image processing, colour spaces, ML metrics | HSV vs CIELAB, mAP metric choice, dataset size, threshold derivation |
| **Dr. Narsimlu Kemsaram** | Robotics, autonomous systems, real-world deployment | Cycle time, system robustness, commercial viability, ROS 2 architecture |
