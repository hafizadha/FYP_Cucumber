# FYP 2 — Next Steps and Improvement Plan

This document outlines the concrete improvements, unfinished components, and validation tasks that transition the project from FYP 1 (proof-of-concept) to FYP 2 (validated, deployable system).

---

## Status Handover from FYP 1

| Component | FYP 1 Status | FYP 2 Starting Point |
|---|---|---|
| Cucumber segmentation model | Trained, validated (mAP@50 = 0.953) | Stable, available immediately |
| Curvature analysis | Implemented; thresholds theoretical | Needs empirical calibration |
| Colour analysis | Implemented; thresholds theoretical | Needs empirical calibration + camera calibration |
| Defect segmentation model | Architecture defined; dataset collected (~280 images); model not trained | Train model; validate against NFR 3 (≥ 70%) |
| Grade fusion (rule logic) | Implemented and tested | Needs empirical validation against NFR 1 (≥ 80%) |
| Robotic arm integration | Not started; ROS 2 architecture designed | Core FYP 2 engineering task |
| Dashboard / visualisation | Streamlit dashboard operational | Minor enhancements (tip-zone display, live camera feed) |
| Testing | Unit tests complete | Integration tests + accuracy benchmarks needed |

---

## Priority 1 — Train and Validate the Defect Model

**What to do:**
1. Complete annotation quality review of the ~280-image defect dataset. Check for class confusion (rot vs scar at boundary cases) and fix inconsistent labels.
2. Recruit a second annotator to re-annotate a 20% random sample. Compute Cohen's kappa to measure inter-annotator agreement.
3. Train YOLOv11n-seg on the defect dataset (same architecture as cucumber model). Use class-weighted loss to up-weight the minority rot class.
4. Evaluate on the held-out test split. Report mAP@50 per class (rot mAP separately from scar mAP) and overall.
5. If mAP falls below 70%: collect additional defect images (target: 500+), apply copy-paste augmentation, and re-train.

**Why this is Priority 1:**
The defect module is the only component that is architecturally complete but not functionally operational. Every grade the FYP 1 system produces is technically incorrect for any defect-present cucumber. Closing this gap is the highest-leverage single task.

---

## Priority 2 — Empirical Threshold Calibration

**What to do:**
1. Collect a labelled calibration dataset: ~150–200 cucumber images with ground-truth grades assigned by at least 3 human graders (majority-vote label).
2. For each image, record the raw metrics from the pipeline: `curvature_ratio`, `yellow_pct`, `weighted_defect_pct`.
3. For curvature thresholds: use ROC analysis to find the `curvature_ratio` threshold that maximises agreement with the human-assigned curvature category.
4. For colour thresholds: find the `yellow_pct` boundary that maximises agreement with human colour grade.
5. For defect thresholds: find the `weighted_defect_pct` boundaries that maximise agreement with human defect severity rating.
6. Update all threshold constants in the codebase with empirically derived values and document the derivation.

**Why this matters:**
All current thresholds are geometric derivations from the written standard, not validated against real cucumber samples and real human grader decisions. The 80% accuracy NFR cannot be measured, let alone met, without empirical thresholds.

---

## Priority 3 — Robotic Arm Integration (ROS 2 + MoveIt 2)

**What to do:**

**Phase A — ROS 2 Node Development:**
1. Implement the Vision Node: subscribes to the camera topic, runs the full grading pipeline, publishes `GradeResult` messages (grade + 3D position + orientation of the cucumber).
2. Implement the Arm Controller Node: subscribes to `GradeResult`, uses MoveIt 2 to plan and execute pick-and-place trajectories to the correct grade bin (A/B/C).
3. Test node communication in isolation (mock grade results → arm executes motion).

**Phase B — Camera-Robot Calibration:**
1. Perform hand-eye calibration: determine the transform from camera frame to robot base frame.
2. Validate that a detected cucumber's pixel position maps correctly to a robot end-effector 3D position.

**Phase C — End-to-End Integration Testing:**
1. Place cucumbers on the sorting tray.
2. Run full pipeline: image → grade → pick → place.
3. Record end-to-end cycle time for each cucumber. Verify ≤ 15 s NFR.
4. Record bin placement accuracy: does each cucumber land in the correct grade bin?

**Estimated time budget:**
- ROS 2 node development: 4–6 weeks.
- Camera-robot calibration: 1–2 weeks.
- Integration testing and debugging: 2–4 weeks.

---

## Priority 4 — Accuracy Validation Against NFR 1 (≥ 80%)

**What to do:**
1. Prepare a 150–200 image test set (separate from the calibration set used for threshold derivation).
2. Recruit 3–5 human graders; run calibration training session (show 20 example images with known grades).
3. Human graders assign A/B/C grades to all test images independently.
4. Run pipeline on same test set; collect grades.
5. Compute accuracy = matches / total (using majority-vote human label as ground truth).
6. Report per-class accuracy (how often are Grade A cucumbers correctly identified as A?).
7. Report confusion matrix (which misclassification errors are most common?).

**Success criterion:** Overall accuracy ≥ 80%.

**If below 80%:**
- Identify the dominant error mode (curvature? colour? defects?) from the confusion matrix.
- Revise the corresponding module's thresholds or algorithm.
- Re-run the evaluation.

---

## Technical Debt and Code Quality Improvements

### 1. Replace Defect Analysis Stub
- File: `defect_analysis.py`
- Current state: Returns `DefectResult(category=NONE, weighted_pct=0.0)` unconditionally.
- Required: Integrate the trained defect model; implement `analyse_defects(mask, image)` fully.

### 2. Camera Colour Calibration
- Add a calibration mode: user places a Macbeth ColorChecker in frame; the system computes per-channel correction factors that normalise the camera's HSV readings to a standard.
- Store calibration factors in a config file; apply them at the start of each analysis session.
- This makes the colour analysis camera-independent and lighting-robust.

### 3. Two-Tier Failure Mode Handling
- Current: all failures → Grade C (reject).
- Required: Distinguish "hard failure" (exception → Grade C) vs "low confidence" (model score < 0.5 → Grade B + manual inspection flag).
- File: `grading.py` → update the `fuse_grades()` function with a confidence parameter.

### 4. Tip-Zone Defect Weighting
- Add a "tip zone" mask: pixels within 15% of each endpoint receive a 0.5× weight multiplier in the defect severity score (UN/ECE FFV-26: tip blemishes are more acceptable).
- Requires knowing endpoint positions, which are already computed by the curvature module.
- File: `defect_analysis.py` — add `tip_mask` parameter.

### 5. Integration Tests for Defect Module
- Once the defect model is trained, add integration tests to `tests/test_defect_analysis.py`.
- Cover: no-defect cucumber (should return NONE), scar-only cucumber (MINOR), rot-heavy cucumber (SEVERE).

### 6. Cross-Validation for Model Evaluation
- Replace single train/test split with 5-fold stratified cross-validation for both the cucumber and defect models.
- Report mean ± std mAP to provide statistically robust accuracy estimates.

---

## Potential Extensions (Beyond Core FYP 2 Scope)

These are stretch goals if core tasks are completed ahead of schedule:

| Extension | Description | Effort |
|---|---|---|
| **Multi-variety support** | Extend the dataset to include gherkins, lemon cucumbers, and Asian long cucumbers. Re-train with variety-specific colour profiles. | High |
| **Conveyor belt integration** | Replace stop-and-grade workflow with continuous belt; use temporal tracking (SORT/ByteTrack) to link detections across frames. | High |
| **3D curvature using stereo camera** | Add a second camera; compute disparity map; extract 3D skeleton for out-of-plane curvature measurement. | Medium |
| **Mobile/edge deployment** | Export models to ONNX or TensorRT; deploy on NVIDIA Jetson Nano or Raspberry Pi 5 with NPU. | Medium |
| **REST API for grade queries** | Wrap the pipeline in a FastAPI endpoint; enables integration with ERP/warehouse management systems. | Low |
| **Explainability heatmaps** | Use GradCAM on the segmentation model to show which image regions influenced the defect detection. | Low |

---

## FYP 2 Milestones Summary

| Milestone | Target Completion | Success Criterion |
|---|---|---|
| M1: Defect model trained and validated | End of Week 4 | mAP@50 ≥ 70% on test split |
| M2: Threshold calibration complete | End of Week 6 | All thresholds empirically derived from labelled data |
| M3: ROS 2 nodes implemented and tested in simulation | End of Week 8 | Vision node → arm controller roundtrip < 3 s |
| M4: Hand-eye calibration complete | End of Week 10 | Position error < 5 mm at pick point |
| M5: Full end-to-end integration test | End of Week 12 | Cycle time ≤ 15 s; bin accuracy ≥ 90% |
| M6: Accuracy validation (NFR 1) | End of Week 14 | Overall grading accuracy ≥ 80% vs human graders |
| M7: Final report and viva preparation | End of Week 16 | All NFRs measured; results documented |
