# Faculty of Computer Science and Information Technology
## University of Malaya — Department of Artificial Intelligence

---

# WIA3002 ACADEMIC PROJECT I
# FINAL YEAR PROJECT REPORT

---

# Multi-Criteria Computer Vision Pipeline for Cucumber Quality Grading and Sorting

**Prepared by**
Hafiz Adha bin Mohd Azahari (S2191266)

**Supervised by**
Dr. Zati Hakim Binti Azizul Hasan

---

## ABSTRACT

The cucumber supply chain faces a persistent quality control problem — manual visual inspection is slow, inconsistent, and leaves no auditable record of why a cucumber was graded a particular way. This project proposes a multi-criteria computer vision pipeline that automatically grades cucumbers based on three visual quality criteria: shape (curvature), surface colour, and surface defects. The system uses a YOLOv11-based instance segmentation model to detect and isolate individual cucumbers, followed by dedicated analysis modules for each criterion. Grading rules are designed to mirror the international cucumber standard (UN/ECE FFV-26 and Codex Alimentarius STAN 184-1993), producing an auditable A/B/C grade where each decision can be traced back to specific measurements. The system is intended to be integrated with a 6-DOF robotic arm for automated sorting.

In FYP 1, the cucumber detection and segmentation model has been trained and evaluated, achieving a mAP@50 of 0.953 — exceeding the 85% non-functional target. The curvature analysis module has been fully implemented and validated. The defect segmentation model is currently being prepared for training, and robotic arm integration is planned for FYP 2.

---

## TABLE OF CONTENTS

1. [Introduction](#1-introduction)
2. [Literature Review](#2-literature-review)
3. [Methodology, Requirements & Analysis and Design](#3-methodology-requirements--analysis-and-design)
4. [Technical Implementation](#4-technical-implementation)
5. [Conclusion](#5-conclusion)
6. [References](#references)
7. [Stakeholder Collaborations](#stakeholder-collaborations)

---

## LIST OF FIGURES

| Figure | Description |
|--------|-------------|
| Figure 1 | Waterfall Model |
| Figure 2 | Overall System Flowchart |
| Figure 3 | System Modules Overview |
| Figure 4 | Dataset Annotation on Roboflow |
| Figure 5 | Training Results — Loss and mAP Curves |
| Figure 6 | Model Evaluation Metrics |
| Figure 7 | Cucumber Detection and Segmentation Inference Output |
| Figure 8 | Curvature Analysis — 4-Panel Step-by-Step Visualisation |
| Figure 9 | Curvature Analysis — RMS Deviation Heatmap |
| Figure 10 | Robot Hardware Setup |
| Figure 11 | Collaboration Letter |

---

## LIST OF TABLES

| Table | Description |
|-------|-------------|
| Table 2.1 | Literature Review Summary |
| Table 3.1 | Functional Requirements |
| Table 3.2 | Non-Functional Requirements |
| Table 4.1 | Software Tools and Frameworks |

---

## LIST OF SYMBOLS AND ABBREVIATIONS

| Abbreviation | Full Form |
|---|---|
| CNN | Convolutional Neural Network |
| ROS | Robot Operating System |
| YOLO | You Only Look Once |
| DOF | Degrees of Freedom |
| HSV | Hue, Saturation, Value |
| mAP | Mean Average Precision |
| ROI | Region of Interest |
| RMS | Root Mean Square |
| NFR | Non-Functional Requirement |

---

## 1. INTRODUCTION

### 1.1 Background

Cucumber is a commercially important vegetable grown and traded at scale across Malaysia and the broader global market. Like most fresh produce, cucumbers are sold across different quality grades — with premium grades commanding higher prices in both local and export markets. Today, the majority of quality grading is still carried out manually: trained workers visually inspect each cucumber for shape, colour, and surface condition before sorting them into separate bins.

This approach works well enough at small scale, but it has two well-known problems. First, even experienced graders can disagree with each other up to 20% of the time, which means the same cucumber may receive different grades depending on who is looking at it. Second, manual inspection leaves no record of *why* a cucumber was graded a certain way, making it difficult for growers to verify results or identify recurring quality issues. As production volumes grow, these inconsistencies and the rising cost of inspection labour become increasingly difficult to manage.

This project addresses these challenges by developing a computer vision pipeline that automatically measures and grades cucumbers across three visual quality criteria — curvature, surface colour, and surface defects — and connects that pipeline to a robotic sorting arm.

---

### 1.2 Motivation

This project is motivated by a specific gap between what international grading standards define and what currently available automated systems can deliver. The UN/ECE FFV-26 standard and Codex Alimentarius STAN 184-1993 lay out clear, explicit rules for grading cucumbers based on visual quality. However, the majority of published automated systems handle only one criterion at a time — shape, or colour, or defects — not all three together. This means no existing single system can produce a grade that fully reflects the standard.

The robot platform used in this project was developed by the Robotedge AI Robotics Lab at Wisma R&D, Universiti Malaya. It is equipped with a 6-DOF robotic arm and an Astra depth camera that captures both colour and depth data simultaneously. This project builds on that platform to develop a grading system that is not only automated but also fully traceable — meaning every grade output includes the individual measurements that led to it, so growers and buyers can understand and verify the result.

---

### 1.3 Problem Statement

Most existing cucumber inspection systems focus on a single quality attribute. This means that to assess a cucumber across all three grading criteria, multiple separate systems would need to run in parallel — which is impractical, expensive, and still does not guarantee consistency with the food standard. These systems also typically produce only a classification label without any breakdown of the reasoning, which limits trust and auditability.

This project aims to develop a unified, multi-criteria computer vision pipeline that grades cucumbers based on curvature, surface colour, and surface defect severity, and combines those measurements into a single auditable grade that is directly aligned with the international cucumber grading standard.

---

### 1.4 Objectives

The objectives of this project are:

1. To develop deep learning segmentation models that detect and isolate individual cucumbers and identify surface defects from RGB images.
2. To implement computer vision analysis modules that measure curvature, surface colour, and defect severity from the segmentation output.
3. To design a grade fusion module that combines the three criteria into a single A/B/C grade aligned with UN/ECE FFV-26.
4. To integrate the grading pipeline with a 6-DOF robotic arm using ROS 2, enabling automated sorting based on the assigned grade.
5. To evaluate the full system's grading accuracy against manually labelled ground truth in a controlled environment.

---

## 2. LITERATURE REVIEW

The following table summarises the key related works reviewed for this project. The review focuses on published automated cucumber inspection systems, with attention to which quality criteria each system addresses and where gaps remain.

**Table 2.1: Literature Review**

| Author(s) & Year | Approach | Criteria Covered | Limitation |
|---|---|---|---|
| Clement et al. (2013) | Chord-based bending angle measurement | Curvature only | Addresses shape alone; no colour or defect analysis. |
| Mia et al. (2021) | CNN binary classification | Defects only (defective vs healthy) | No surface area measurement; cannot determine defect severity or apply tolerance percentages. |
| Nuraini et al. (2023) | HSV and CIELAB colour feature extraction | Surface colour / ripeness only | Single criterion; shape and defects are not considered. |
| Sajad et al. (2024) | CNN with Global Average Pooling | Defects and curvature (classification only) | Outputs a class label only — no surface fraction measurement, so food standard tolerances cannot be applied numerically. |
| Liu et al. (2024) | Deep learning + load cell | Mass-based grading | Relies on a physical sensor rather than visual analysis; colour and defects are not assessed. |
| Liu et al. (2025) | YOLOv8-based disease lesion detection | Disease / defect detection only | Focused on disease identification, not the full set of visual quality attributes required for commercial grading. |

**Gap identified.** No reviewed work combines curvature, surface colour, and surface defect analysis into a single unified grading output that is aligned with an international food standard and provides full measurement traceability. This project addresses that gap directly.

---

## 3. METHODOLOGY, REQUIREMENTS & ANALYSIS AND DESIGN

### 3.1 Research Methodology

> **[FIGURE 1 — Waterfall Model diagram. Insert from slides.]**

The Waterfall methodology was selected for this project because of the hard sequential dependencies in the development process. The dataset must be collected and annotated before the model can be trained. The trained model must produce reliable segmentation masks before the analysis modules can be validated. The analysis modules must produce accurate measurements before the grading thresholds can be calibrated. Because each phase depends on the output of the one before it, iterative methods like Agile would not offer meaningful benefit here.

The grading criteria are also fixed by an international food standard, which means there are no evolving stakeholder requirements to accommodate through iteration. Waterfall allows each phase to be properly documented and verified before the next begins — a structure that maps cleanly to the FYP reporting format as well.

The project follows five phases: requirements gathering, system design, implementation, testing, and deployment. FYP 1 has completed requirements gathering, system design, and the implementation of Module 1 (the perception and grading pipeline).

---

### 3.2 Requirements

#### 3.2.1 Functional Requirements

**Table 3.1: Functional Requirements**

| # | Functional Requirement |
|---|---|
| FR1 | The system must detect and generate a pixel-accurate segmentation mask for each cucumber in an image, including when multiple cucumbers are present simultaneously. |
| FR2 | The system must measure the curvature of each detected cucumber and classify it as straight, slightly crooked, or crooked. |
| FR3 | The system must analyse the surface colour of each detected cucumber and report the percentage of green and yellow surface coverage. |
| FR4 | The system must detect surface defects (rots and scars) on each cucumber and report defect coverage as a percentage of the total cucumber surface. |
| FR5 | The system must combine the curvature, colour, and defect results to produce a single A/B/C grade for each cucumber. |
| FR6 | The system must transmit the cucumber's grade and 3D pick coordinates to the robotic arm controller for bin sorting. |
| FR7 | Every grade output must include a full measurement breakdown — curvature ratio, colour percentages, defect severity — to support traceability. |

#### 3.2.2 Non-Functional Requirements

**Table 3.2: Non-Functional Requirements**

| # | Requirement | Target | Rationale |
|---|---|---|---|
| NFR1 | Overall grading accuracy vs manual human grader | ≥ 80% | Human graders only agree with each other approximately 80–85% of the time. Fusing three criteria means errors compound — a realistic combined target is 80%. |
| NFR2 | Cucumber segmentation accuracy (mAP@50) | ≥ 85% | The segmentation mask feeds all downstream analysis. Below 85%, background contamination affects every measurement. |
| NFR3 | Defect segmentation accuracy (mAP@50) | ≥ 70% | Defects are smaller, more irregular, and supported by a smaller dataset than the full cucumber. A 15% lower target reflects this inherent difficulty gap. |
| NFR4 | End-to-end cycle time (image to sorting action) | ≤ 15 seconds | Vision processing takes under one second. The physical arm motion takes 5–10 seconds at safe joint speeds for a student-built 6-DOF arm. 15 seconds is the realistic ceiling. |

---

### 3.3 Analysis and Design

> **[FIGURE 2 — Overall System Flowchart. Insert from slides.]**

Figure 2 shows the overall system flow. The process begins when a cucumber or a tray of cucumbers is placed in the camera's field of view. The Astra depth camera captures an RGB image, which is passed to the cucumber segmentation model. For each cucumber detected, the system crops out a clean region of interest and sends it through three analysis modules in parallel: curvature, colour, and defect. The outputs are then passed to the grade fusion module, which applies the grading rules and assigns a final A/B/C grade. The grade, along with the 3D coordinates from the depth frame, is sent to the ROS 2 arm controller, which picks up the cucumber and places it in the appropriate bin.

> **[FIGURE 3 — System Modules diagram. Insert from slides.]**

The system is divided into three modules:

**Module 1 — Perception and Grading Pipeline**
This module covers everything from image capture to grade output. It includes the cucumber detection and segmentation model, the three quality analysis modules (curvature, colour, and defects), and the grade fusion logic. Module 1 is the core contribution of FYP 1.

**Module 2 — Robotic Sorting System Integration**
This module connects the grading pipeline to the physical robotic arm. It uses ROS 2 nodes to pass the grade and 3D position to a MoveIt-based arm controller, which plans and executes the pick-and-place motion. This module is the primary development focus of FYP 2.

**Module 3 — Testing and Evaluation**
This module validates the full system against real cucumbers with known ground-truth grades. It covers empirical calibration of the grading thresholds, accuracy testing against the 80% NFR, and user acceptance testing with the project collaborator.

---

## 4. TECHNICAL IMPLEMENTATION

### 4.1 Hardware and Tools

The robot hardware used in this project was developed by the Robotedge AI Robotics Lab at Wisma R&D, Universiti Malaya. The platform is equipped with:

- A 6-DOF robotic arm with a custom end-effector designed for picking and sorting elongated produce
- An Astra depth camera that captures synchronised RGB and depth frames in a single device
- A ROS 2-based control architecture that allows each software component to be developed and tested independently as modular nodes

> **[FIGURE 10 — Robot hardware setup. Insert photo from slides or lab.]**

The software tools used in this project are listed in Table 4.1.

**Table 4.1: Software Tools and Frameworks**

| Category | Tool / Framework |
|---|---|
| Operating System | Linux (Ubuntu) |
| Robot Framework | ROS 2 |
| Programming Language | Python |
| Image Annotation & Preprocessing | Roboflow |
| Model Training | Google Colab |
| Detection and Segmentation Model | YOLOv11-seg (Ultralytics) |
| Motion Planning | MoveIt |
| Development IDE | Visual Studio Code |

---

### 4.2 Module 1: Perception and Grading Pipeline

Module 1 is the core of FYP 1. It takes a raw image as input and produces a graded, measurement-backed result for every cucumber detected in that image. In FYP 1, the cucumber detection model and the curvature analysis module have been fully implemented and validated. The colour analysis module has also been implemented and will be detailed in the FYP 2 report. The defect analysis module is currently in the dataset preparation phase.

#### 4.2.1 Dataset Preparation

The cucumber dataset was assembled from multiple open-source sources — Roboflow, Mendeley, and Google Images — to ensure variety in cucumber shape, size, background, lighting condition, and orientation. A total of approximately 1,400 images were collected and annotated with instance segmentation masks using Roboflow.

The dataset was split into training (70%), validation (20%), and testing (10%) sets. All images were resized to 640×640 pixels. To improve model robustness without requiring additional data collection, several augmentation techniques were applied during training: mosaic composition, mix-up blending, copy-paste augmentation, HSV colour jitter, rotation up to 10°, and random scaling. These augmentations expose the model to thousands of realistic variations of each cucumber image, effectively multiplying the training data.

> **[FIGURE 4 — Dataset annotation on Roboflow. Insert from slides.]**

#### 4.2.2 Model Training

YOLOv11-seg was selected as the detection and segmentation model. It performs instance segmentation — meaning it not only labels each pixel as "cucumber" or "background," but it also assigns separate identities to each individual cucumber. This is essential when multiple cucumbers overlap or touch on a tray, as it prevents the system from treating two touching cucumbers as one object.

Training was conducted on Google Colab using the Ultralytics YOLOv11 framework. The model was initialised from COCO-pretrained weights, which gives the backbone a head start — it already understands general shapes, edges, and textures before seeing a single cucumber. This transfer learning approach is what allows the model to learn effectively from a dataset of only ~1,400 images. Early stopping was configured with a patience of 40 epochs to prevent the model from overfitting to the training data.

> **[FIGURE 5 — Training results: loss curves and mAP over epochs. Insert from slides.]**

#### 4.2.3 Model Evaluation

After training, the model was evaluated on the held-out test set using the mAP@50 metric. mAP@50 measures how well the predicted segmentation masks overlap with the true cucumber outlines — a higher score means the masks are more precise.

> **[FIGURE 6 — Model evaluation metrics (precision, recall, mAP table). Insert from slides.]**

The cucumber segmentation model achieved a **mAP@50 of 0.953**, which exceeds the NFR2 target of ≥ 85%. The training and validation loss curves tracked each other closely without diverging, confirming that the model generalised well and did not overfit to the training data.

> **[FIGURE 7 — Cucumber detection and segmentation inference output (single and multi-cucumber). Insert from slides.]**

#### 4.2.4 Curvature Analysis

Once a cucumber has been segmented, its straightness is measured using a skeleton-and-chord method. This approach is scale-invariant — a small gherkin and a long English cucumber are judged on the same scale — and it does not require any template or assumed cucumber shape.

The process works in four steps:

**Step 1 — Skeletonisation.** The filled binary mask of the cucumber is reduced to a single-pixel-wide centreline that runs along the cucumber's spine. Think of it as finding the backbone of the cucumber from its silhouette.

**Step 2 — Longest-path extraction.** The centreline is analysed as a network of connected points, and the longest continuous path through it is selected. This automatically discards short side branches caused by surface bumps or mask imperfections, leaving only the true spine.

**Step 3 — Chord measurement.** The straight-line distance between the two endpoints of the path is calculated. This is the cucumber's "ruler length" — how long it would be if it were completely straight.

**Step 4 — RMS deviation.** For each point along the spine, the perpendicular distance from that point to the chord line is measured. The Root Mean Square of all these distances gives a single number: the average amount the cucumber bends away from straight. Dividing this by the chord length produces a percentage — the curvature ratio.

> **[FIGURE 8 — Curvature analysis 4-panel visualisation: original ROI → binary mask → skeleton path extraction → RMS deviation heatmap. Insert from slides or pipeline output.]**

> **[FIGURE 9 — Single-panel RMS deviation heatmap (dashboard view). Insert from slides or pipeline output.]**

The curvature ratio is then used to assign a curvature category:

| Category | Curvature Ratio | Basis |
|---|---|---|
| STRAIGHT | < 3% | Codex Alimentarius Class I: ≤ 10 mm bend per 10 cm length |
| SLIGHTLY CROOKED | 3% – 15% | Class II tolerance band |
| CROOKED | ≥ 15% | Exceeds Class II limit — reject |

These thresholds are theoretical placeholders derived from the food standard. Empirical calibration against human-labelled cucumbers will be carried out in Module 3 during FYP 2.

#### 4.2.5 Grade Fusion

After the three analysis modules have each produced their outputs, the grade fusion step combines them into a single final grade. The fusion uses a veto-based rule structure that mirrors the logic of UN/ECE FFV-26 — specifically, the standard's principle that any one disqualifying characteristic is enough to downgrade the entire produce.

The rules are:

- **Grade C (reject):** if any single criterion is at its worst level — curvature is CROOKED, colour is Grade C, or defects are SEVERE — the cucumber receives Grade C, regardless of its scores on the other two criteria.
- **Grade A (premium):** if all three criteria simultaneously meet their best levels — curvature is STRAIGHT, colour is Grade A, and defects are NONE — the cucumber receives Grade A.
- **Grade B (standard):** all other combinations fall into Grade B.

The system also handles two edge cases. If YOLO detects a cucumber with low confidence, a `low_confidence` flag is attached to the result. If any analysis module fails to return a measurement, the system conservatively assigns Grade C rather than guessing — this ensures the system is biased toward over-rejection rather than over-acceptance in uncertain situations.

---

### 4.3 Module 2: Robotic Sorting System Integration

Module 2 connects the grading pipeline to the physical robotic arm and handles the automated bin sorting. This module is currently in the planning and early simulation stage and will be fully implemented in FYP 2.

The integration is built on ROS 2's node-based architecture. The vision pipeline runs as one ROS 2 node and publishes, for each graded cucumber, a message containing three pieces of information: the assigned grade (A, B, or C), the 3D centroid position computed from the Astra depth frame, and the estimated orientation angle derived from the segmentation mask. A separate arm controller node subscribes to these messages and passes the position data to MoveIt, which plans a collision-free motion path and sends the resulting joint commands to the robotic arm.

The arm then moves to the cucumber's position, grasps it, and deposits it into the bin corresponding to its grade. Three bins are used, one per grade level. When multiple cucumbers are present in a single image, the pipeline grades each one independently and the arm handles them sequentially.

> **[FIGURE 10 — Robot arm simulation or hardware photo. Insert from slides.]**

---

## 5. CONCLUSION

This project develops a multi-criteria computer vision pipeline that grades cucumbers based on curvature, surface colour, and surface defects, and produces an auditable A/B/C grade aligned with the UN/ECE FFV-26 international standard. The key design decision is to use deep learning for the perception layer — where it handles the difficult task of separating and segmenting individual cucumbers — and deterministic classical computer vision for the measurement and grading layers, where transparency and traceability are essential.

In FYP 1, the cucumber segmentation model has been trained and achieves a mAP@50 of 0.953, which exceeds the 85% non-functional target. The curvature analysis module has been fully implemented and validated using the skeleton-and-chord RMS deviation method. The colour analysis module has been implemented and is ready for empirical calibration. The defect analysis module design is complete, with model training pending dataset finalisation. Robotic arm integration (Module 2) and full system validation (Module 3) are the primary goals for FYP 2.

Based on panel feedback, future work will include empirical calibration of the grading thresholds against human-labelled cucumbers, completion of the defect segmentation model training, real-world testing under varied lighting conditions, and closed-loop verification of sorting accuracy after placement.

---

## REFERENCES

Clement, J., Nourrisson, D., Fournier, C., & de Givry, S. (2013). Extraction and analysis of cucumber shape using computer vision. *Computers and Electronics in Agriculture*, 99, 21–30.

Liu, Y., et al. (2024). Cucumber mass grading using deep learning. *Computers and Electronics in Agriculture*, 220, 108900.

Liu, Y., et al. (2025). Cucumber disease detection using YOLOv8-based segmentation. *Precision Agriculture*, 26, 112–130.

Mia, M. S., et al. (2021). Automated detection of cucumber surface defects using convolutional neural networks. *Journal of Agriculture and Food Research*, 4, 100127.

Nuraini, A., et al. (2023). Colour-based ripeness detection for cucumber using HSV and CIELAB feature analysis. *Agronomy*, 13(8), 2045.

Sajad, M., et al. (2024). CNN-based cucumber defect classification using global average pooling. *IEEE Access*, 12, 55432–55445.

United Nations Economic Commission for Europe. (2023). *UNECE Standard FFV-26 concerning the marketing and commercial quality control of cucumbers*. United Nations.

Food and Agriculture Organization of the United Nations. (1993). *Codex Standard for Cucumbers STAN 184-1993*. Codex Alimentarius Commission.

---

## STAKEHOLDER COLLABORATIONS

> **[FIGURE 11 — Collaboration letter. Insert from docs/ or supervisor-provided file.]**
