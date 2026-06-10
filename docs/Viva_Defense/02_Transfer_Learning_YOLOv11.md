# Transfer Learning with YOLOv11-seg (Instance Segmentation)

---

## How It Works

### What is Transfer Learning?

Transfer learning reuses a model previously trained on a large dataset (COCO: 118,000 images, 80 classes) as a starting point, then fine-tunes it on a small domain-specific dataset. The pretrained backbone has already learned low-level features (edges, textures, shapes) — fine-tuning teaches it high-level, domain-specific patterns without training from scratch.

### YOLOv11-seg Architecture

YOLOv11-seg is an **instance segmentation** model: it outputs per-instance bounding boxes **plus pixel-accurate masks** for each detected object.

Pipeline:
1. **Backbone (CSPNet):** Extracts feature maps at multiple scales (P3/P4/P5).
2. **Neck (PANet):** Fuses multi-scale features via top-down and bottom-up pathways.
3. **Detection Head:** Predicts bounding boxes + class scores per anchor.
4. **Mask Head:** Predicts prototype masks; combines prototypes with per-instance coefficients to produce pixel-level segmentation.

### Training Configuration

| Parameter | Value |
|---|---|
| Base weights | COCO-pretrained YOLOv11n-seg |
| Dataset size | ~1,400 annotated cucumber images |
| Split | 70% train / 20% val / 10% test |
| Input resolution | 960×960 px (higher than default 640 to preserve fine shape detail for segmentation) |
| Epochs | 300 max (early stopped at ~250; patience=40) |
| Optimiser | SGD with cosine LR schedule (`cos_lr=True`) |
| Batch size | 8 (constrained by GPU memory) |
| Augmentation | Mosaic (`close_mosaic=20`), mix-up (0.15), copy-paste (0.3), HSV jitter, rotation ±10°, scale ±50% |

### Augmentation Techniques Explained

- **Mosaic:** Combines 4 images into one training sample — forces the model to detect objects at varying scales and in crowded scenes.
- **Mix-up:** Blends two images with a random alpha weight — improves generalisation to ambiguous backgrounds.
- **Copy-paste:** Pastes segmented cucumber instances onto new backgrounds — artificially increases pose and context diversity.
- **HSV jitter:** Randomly shifts Hue, Saturation, Value — teaches colour invariance (critical given varying lighting in fruit markets).

### Result

- **Cucumber segmentation mAP@50 = 0.953** — significantly exceeds the 85% NFR target.

---

## Justification for Using YOLOv11-seg

**1. Instance segmentation is necessary, not optional.**
The downstream analysis modules (curvature, colour, defects) all operate on the **individual cucumber's mask**, not a bounding box. A bounding box crop of two touching cucumbers would include pixels from both, corrupting the colour percentage and curvature skeleton. Only instance segmentation provides per-cucumber pixel masks.

**2. Small dataset — transfer learning is the only viable path.**
Training a segmentation model from scratch requires hundreds of thousands of samples. With ~1,400 images, transfer learning from COCO-pretrained weights is the standard, validated approach. The COCO backbone already understands elongated objects, surface textures, and varying scales — all directly applicable to cucumbers.

**3. YOLO is the current industry standard for real-time object detection and segmentation.**
YOLOv11 is the latest release in the Ultralytics family, with state-of-the-art accuracy/speed trade-offs. For a robotic sorting application requiring ≤15 s cycle time, a single-stage detector is necessary — two-stage detectors (Mask R-CNN) are significantly slower and add latency that would violate the cycle time NFR.

**4. Ultralytics ecosystem reduces engineering overhead.**
The Ultralytics library provides training, validation, export, and inference in a single consistent API. For a student project without an ML infrastructure team, this significantly reduces the risk of implementation errors in training pipelines.

**5. YOLOv11 is validated for cucumber-specific tasks in peer-reviewed literature.**
Liu et al. (2025) used YOLOv11n as the baseline for YOLO-Cucumber, a disease detection system tested on 4,740 cucumber images across five disease classes, achieving 93.8% mAP@50 at 218 FPS. They compared YOLOv11n against YOLOv3, YOLOv5s, YOLOv6, YOLOv7-tiny, YOLOv8n, and Faster R-CNN — YOLOv11n outperformed all in the accuracy/size/speed trade-off for agricultural tasks. This is direct peer-reviewed evidence that YOLOv11 is the right architectural choice for cucumber visual analysis.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Why YOLOv11? Is it even peer-reviewed? Why not a proven model like Mask R-CNN?"

**Who asks this:** Dr. Woo Chaw Seng (image processing / ML specialist).

> *"YOLOv11 is very new. There is limited peer-reviewed literature on it. Mask R-CNN has extensive published benchmarks for instance segmentation. Why did you choose an unvalidated model?"*

**Defense:**

YOLOv11 is the latest release of the Ultralytics YOLO family, which has been peer-reviewed and benchmarked across COCO, VisDrone, and agricultural datasets since YOLOv5 (Jocher et al., 2020+). The architectural improvements in v11 are incremental, not revolutionary — they build on the same backbone/neck/head paradigm validated through YOLOv5, v7, v8, v9.

More importantly, I chose YOLOv11 based on **empirical evidence**: I achieved mAP@50 = 0.953 on my validation set. The model demonstrably works for this task. "Proven" does not mean old — it means validated for the specific use case, which I have done.

Mask R-CNN, while academically dominant in benchmarks, operates at ~5 FPS on equivalent hardware. For a robotic sorting pipeline requiring ≤15 s total cycle time, a 200 ms/image inference is vastly preferable to a 5× slower two-stage architecture.

---

### Attack 2 — "Your dataset is only 1,400 images. Isn't that too small for deep learning?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"Deep learning typically requires tens of thousands of samples. With only 1,400 images, your model could be overfitting or failing to generalise to new cucumber varieties."*

**Defense:**

The concern about overfitting is valid in general but mitigated here by three factors.

First, **transfer learning dramatically reduces the data requirement**. The COCO-pretrained backbone already generalises across object types. Fine-tuning requires far fewer samples than training from scratch — agricultural papers (e.g., Ranpara et al., 2024 on grape disease) report strong results with 500–2,000 annotated images using YOLO transfer learning.

Second, **heavy augmentation** (mosaic, mix-up, copy-paste, HSV jitter) effectively multiplies the training distribution, significantly reducing overfitting risk.

Third, the **validation mAP@50 = 0.953** demonstrates generalisation — it was measured on the held-out 10% test split, not the training set. If the model were overfitting, the validation score would diverge from the training score. I monitored the training/validation loss curves and applied early stopping at patience=40, which halted training when validation loss stopped improving.

---

### Attack 3 — "Why not use a simpler classical method for segmentation? Why do you need deep learning just to find a cucumber?"

**Who asks this:** Dr. Narsimlu Kemsaram (prefers robust, explainable systems).

> *"Cucumbers are simple, uniform green objects on a plain tray. Couldn't you segment them with colour thresholding or GrabCut instead of training a neural network?"*

**Defense:**

A fair question for single-cucumber scenarios. However, the problem scope requires handling **multiple touching cucumbers** placed together on a sorting tray (real market scenario). Classical colour thresholding cannot separate two touching cucumbers of similar colour — it would return a merged blob, not individual instances. GrabCut requires a user-supplied bounding box and cannot initialise automatically in a real-time pipeline.

Instance segmentation is the only approach that produces **individual, labelled masks** for each cucumber simultaneously, regardless of how many are touching. This is architecturally necessary for the downstream per-cucumber analysis.

Additionally, real-market cucumbers vary in shade (pale green, deep green, partially yellowed). A fixed HSV threshold for segmentation would fail on these variations — exactly the problem transfer learning solves.

---

### Attack 4 — "You only tested on your own dataset. How do you know it generalises?"

**Who asks this:** Either panelist.

> *"Your dataset was collected and annotated by you. It may have selection bias — you may have photographed cucumbers in the same lighting, same tray, same angle. How can you claim your model generalises?"*

**Defense:**

This is a legitimate limitation I acknowledge. The dataset was sourced from multiple origins — Roboflow agricultural datasets, Mendeley cucumber datasets, and self-collected images — specifically to introduce variety in lighting, angle, background, and cucumber variety. However, I do not claim the model generalises to all agricultural deployments.

The scope statement is explicit: **controlled laboratory environment with an industrial light hood**. This is a standard constraint in commercial sorting lines (e.g., ISO 8586 food sensory evaluation uses controlled lighting). The system is not claimed to work on outdoor fields or moving conveyors — that is a FYP 2+ extension.

The honest answer is: generalisation to unseen environments requires a larger, more diverse dataset, which is a documented future work item.
