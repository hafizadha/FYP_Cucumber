# Viva Defense Document — Cucumber Grading & Sorting System (FYP 1)

**Candidate:** Hafiz Adha bin Mohd Azahari (S2191266)
**Supervisor:** Dr. Zati Hakim Azizul Hasan
**Panel:** Dr. Narsimlu Kemsaram (robotics / autonomous systems), Dr. Woo Chaw Seng (image processing / ML)

**Posture for FYP 1:** This is a *theoretical / methodology* viva. The panel cannot see the code — only the slides and the report. They will attack the **methodology decisions** themselves: *why* I chose machine vision over a CNN classifier, *why* YOLO over other detectors, *why* HSV over RGB or CIELAB, *why* rule-based grading over ML, *how* I ensure my analysis is robust under different lighting, etc. The defence below is organised around those methodology-level attacks, not the implementation.

---

## 1. Methodology Defences — The Big "Why" Questions

These are the most likely top-level attacks on the methodology. Each defence is kept short enough that I can actually deliver it in viva.

---

### Q1. "Why a machine vision pipeline at all? Why not just train one big CNN classifier (or a multi-task deep learning model) on the whole image to output A/B/C directly?"

**Short answer:** Because my system is actually a **hybrid** — I use deep learning where it is strong (visual perception, segmentation) and classical machine vision where it is strong (deterministic measurement and decision-making). Replacing the entire pipeline with one end-to-end deep model would be the wrong tool for most of the job, for six concrete reasons.

**The reasoning (six layers, strongest first)**

**1. Explainability and traceability — required by the problem statement, not optional.**
My problem statement explicitly demands "100 % produce traceability". A monolithic CNN that outputs only "A/B/C" is a black box — if a farmer asks *"Why was this rejected?"*, the model cannot answer. My pipeline can: it reports "23 % yellow surface, curvature ratio 0.17, 8 % scar area → Grade C". Every grade decomposes into quantitative reasons a human can re-check. This is non-negotiable for a stakeholder-facing system.

**2. Standards compliance — the food standard is itself rule-based.**
UN/ECE FFV-26 and Codex Alimentarius STAN 184-1993 define cucumber grades using **explicit percentage rules** ("≤ 1/5 surface discolouration", "≤ 10 mm bend per 10 cm length"). Implementing those rules *literally* with measurement + thresholds is a faithful operationalisation of the standard. A CNN classifier *approximates* the same rules with a black-box function — that approximation can never be certified against the standard because no one can prove which rule the network has learned.

**3. Data requirements — I do not have, and cannot get, the labels DL would need.**
An end-to-end A/B/C CNN would need **thousands of human-graded cucumbers** as training labels. The labels would themselves be noisy because human graders only agree 80–90 % of the time. Training a deep classifier on noisy labels produces a noisy model that inherits all the disagreement. My approach side-steps this: I do not learn the grading function — I implement the standard directly and only use DL for the visual perception (segmentation), which has clean ground truth (a polygon mask is either right or wrong, no inter-rater disagreement).

**4. Generalisation across varieties, cameras, and lighting.**
A CNN classifier trained on one variety of cucumber under one lighting condition can fail silently on a new variety. My methodology generalises by **construction**: percent-of-surface-yellow works on any green cucumber regardless of variety; RMS-deviation-over-chord works on any elongated convex shape regardless of size. The HSV colour space adds lighting robustness. A black-box CNN gives me none of these guarantees.

**5. Maintainability and stakeholder control.**
If the food standard changes, or my collaborator wants stricter colour criteria for export-grade produce, I change **one number** in the rules. A CNN would need a full retraining run with new labels — months of work and ML expertise the collaborator does not have. The pipeline keeps grading control in the *domain expert's* hands, not the ML engineer's.

**6. Debuggability and failure-mode predictability.**
When my pipeline produces a wrong grade, I can trace it: was the segmentation off? The HSV threshold? The curvature skeleton? Each stage is independently testable. A CNN classifier that mis-grades is a debugging nightmare — you cannot point to *which* feature it got wrong. Its failure modes are also unpredictable; it may fail on inputs that look correct to a human (a well-known property of deep models).

**The deeper point: I am not anti-deep-learning.**
I use YOLOv11-seg (deep learning) for the perception layer because that is what DL is good at — extracting visual features from pixels. I use classical machine vision for the measurement and decision layers because that is what classical CV is good at — producing deterministic, auditable numbers from clean input. **The methodology choice is to apply each paradigm to the part of the problem where it is strongest.** Replacing the classical layer with another deep model would not improve the system; it would make it less explainable, less standards-compliant, and harder to deploy responsibly.

**What the literature proves — and where the gap sits:**
Every paper in my literature review is excellent at *one* criterion and silent on grading. Liu et al. (2024) built MassNet: MAPE 3.9% for mass prediction, 93% grading efficiency — but mass only, no shape or surface analysis. Liu et al. (2025) built YOLO-Cucumber: 93.8% mAP@50 for disease detection — visual perception only, no grade output. Golzar et al. (2024) built CNN-GAP: 94.14% on shape classification (straight/curved/defective) — a label per image, no surface percentage measurement. Clement et al. (2013) achieved 99% on curvature classification — shape only. Mia et al. (2021) hit 93.23% on disease recognition — disease only. Not one of these papers produces an auditable grade tied to an international standard. That is not a criticism — they are each excellent perceptual solutions. The gap is that *grading* requires combining multiple perceptions into one standards-compliant, explainable decision. None of them do that.

**One-liner to memorise:** *"I use deep learning where it is strong — perception — and classical machine vision where it is strong — measurement and standards-compliant decisions. Every paper in my literature review solves a perception problem; not one solves the grading problem. That is the gap my work fills."*

---

### Q1b. "For curvature and colour specifically — those are simple measurements. Why not train a CNN to classify 'straight / slightly crooked / crooked' and 'green / yellow' directly from the ROI image?"

**Short answer:** Because classical CV for measurement is not a weaker substitute for a neural network — it is the **correct** tool. A CNN approximates the food standard; the skeleton-chord and HSV methods **implement** it.

**The reasoning**

**1. The standard specifies measurements, not categories.**
UN/ECE FFV-26 defines Class I as "≤ 10 mm bend per 10 cm of length" and "≤ 5 % yellow surface." A CNN classifier that outputs "slightly crooked" cannot be verified against "≤ 10 mm per 10 cm" — there is no way to prove that the decision boundary it learned corresponds to that specific number. My RMS skeleton method produces a **dimensionless ratio** (RMS deviation / chord length) that is a direct, auditable operationalisation of that 10 mm/10 cm number. The number can be reproduced by a human with a ruler; the CNN category cannot.

**2. Two-class problems with large feature separation do not need a neural approximator.**
Green and yellow sit approximately 70° apart on the hue axis — this is not a subtle distinction. A CNN trained to classify them would converge on essentially the same hue boundary my adaptive HSV gate implements, but with thousands of parameters no one can inspect and thousands of labelled examples needed to train it. Nuraini et al. (2023) needed CIELAB *and* HSV *and* LDA together for **six** tomato ripeness stages (Mature Green → Breaker → Turning → Pink → Light Red → Red Ripe) precisely because those six-class transitions are subtle and the colour separation is small. I have **two** classes (green, yellow) separated by 70° of hue — HSV alone already achieves the discriminative power Nuraini needed a full multi-space pipeline to reach.

**3. Golzar et al. (2024) is the definitive proof of this limitation.**
CNN-GAP achieved **94.14%** classifying cucumbers as straight / curved / defective — the highest shape classification accuracy in the reviewed literature. But the model outputs a black-box category. It cannot tell a farmer "your cucumber deviates 7 mm per 10 cm, which is within Class I tolerance." My skeleton method produces exactly that number. The CNN and my method may classify the same cucumber identically, but only mine **explains why** — which is the non-negotiable traceability requirement in the problem statement.

**4. Calibration and maintainability.**
If the food standard is updated from 10 mm/10 cm to 8 mm/10 cm tolerance, I update a single constant. A retrained CNN needs new labels reflecting the new boundary, and there is no guarantee the network learns the correct threshold from those labels — it will learn whatever boundary minimises the loss on the available sample. The classical approach is directly maintainable by a domain expert; the CNN approach is not.

**One-liner to memorise:** *"For measurement tasks, classical CV implements the food standard directly. A neural network approximates it — and the approximation can never be certified. Golzar et al.'s 94% CNN can classify curvature but cannot say '8 mm per 10 cm — Class I.' My skeleton method can."*

---

### Q2a. "Why YOLOv11-seg for cucumber segmentation? Why not Mask R-CNN, U-Net, or DETR?"

**Short answer:** Cucumbers on a tray may touch each other, so I need **instance** segmentation that runs in real time. YOLO is the only option that gives me both.

**The reasoning**

- **U-Net** is *semantic* segmentation only — it labels every cucumber pixel as "cucumber" but cannot tell two touching cucumbers apart. A tray with three touching cucumbers would be one giant blob, which breaks the rest of my pipeline (curvature needs one centreline per cucumber).
- **Mask R-CNN** does instance segmentation correctly but is two-stage (region proposal + mask head) — typically 2–3× slower than YOLO. For a sorting line, that latency is a problem.
- **DETR / Mask2Former** (transformer-based) need much more training data and many more epochs to converge. My ~ 1400-image dataset is too small.
- **YOLOv11-seg** does instance segmentation in a single forward pass, separates touching cucumbers natively, and runs above 30 FPS. It is the only one of the four that satisfies all three requirements (speed + instance separation + small-dataset friendliness).

---

### Q2b. "Why YOLOv11-obb for defect detection? Couldn't a classifier like ResNet or a CNN with GAP (like Sajad's) work?"

**Short answer:** Because a classifier outputs only a label per image — it cannot tell me *where* a defect is, how long it is, or whether it is a rot or a scar. OBB detection gives me defect location, dimensions, and class — the three things UN/ECE FFV-26 actually specifies as tolerance criteria.

**The reasoning**

- A classifier outputs a label per image: "has defect" or "no defect". It cannot tell me *where* the defect is, how long the scratch is, or whether the rot is large enough to matter.
- UN/ECE FFV-26 specifies defect tolerances in **absolute dimensions**, not surface fractions: scars are tolerated up to a maximum length in cm (Class I) or total area in cm² (Class II). Rots are a categorical rejection criterion — any rot present disqualifies the cucumber from all classes. Neither of these requires pixel-level segmentation.
- Sajad (2024) used a CNN-with-GAP classifier and got 86% precision, but outputs only *"defective / curved / sound"*. He cannot say "this scratch is 25 mm — within Class I tolerance" or "rot detected — categorical reject." My OBB methodology can.
- OBB detection separates rot instances from scar instances spatially and gives each instance's dimensions. The OBB major axis gives the defect *length* in pixels — directly convertible to mm using the Astra depth camera's scale. This is the measurement the standard specifies.

**Why OBB over normal bbox?**
Cucumbers lie at arbitrary angles on a tray. Their defects (scratches, scars) are also elongated and angled. For a scratch at 45° to the image axes, a standard axis-aligned box overestimates the scratch length by up to √2 (41% error). The OBB aligns with the defect's true orientation and gives its actual length — the measurement the standard requires. YOLOv11-obb uses the same backbone, same training framework, and same Ultralytics API as the cucumber segmentation model, requiring no additional engineering infrastructure.

---

### Q2c. "Why use YOLOv11-obb for the defect model? Why not the same architecture as the cucumber model?"

**Short answer:** The cucumber model uses YOLOv11-seg because pixel masks are required for colour analysis and curvature. The defect model uses YOLOv11-obb because defect tolerances in FFV-26 are specified as dimensions (length in cm, area in cm²), not surface fractions. Different criteria — different correct tools.

**The reasoning**

- **Criterion-specific measurement alignment:** colour tolerances in FFV-26 are surface fractions → segmentation gives pixel counts for fraction computation ✓. Defect tolerances in FFV-26 are absolute dimensions (scar length in cm, scar area in cm², rot presence/absence) → OBB gives major axis length → converted to mm via depth camera ✓.
- **Consistency in toolchain:** both models run on the same Ultralytics framework (YOLOv11-seg and YOLOv11-obb share the same backbone and training API). The ROS 2 node structure is identical — only the output format changes from `mask` to `obb`.
- **Literature precedent — Clement (2013) establishes the measurement-unit principle:** The curvature method is a dimensional measurement (mm per 10 cm of length) that matches the standard's own language exactly — not a pixel-relative number. Defect analysis should follow the same principle: FFV-26 specifies defect tolerances in cm and cm², so the defect module must produce cm and cm² measurements. OBB provides these; pixel-percentage does not.
- **Honest fallback:** if Module 3 testing shows the OBB defect model is underperforming, switching to YOLOv11n-obb (nano variant) reduces overfit risk. The methodology stays the same; only the variant changes.

---

### Q2d. "What happens if the cucumber segmentation is wrong? Does the defect segmentation also fail?"

**Short answer:** Yes — and that is by design. The two models are **stacked**, not parallel. If cucumber detection fails, the system stops and re-captures rather than producing a garbage grade.

**The reasoning**

- The pipeline is: **cucumber model → ROI crop → defect model runs on the ROI**. The defect model never sees the full image; it only sees the cropped cucumber.
- If the cucumber model misses the cucumber entirely, no ROI is produced, so the defect model never runs. The system logs a "no detection" event.
- If the cucumber mask is loose (background bleeds in), the defect OBB model might fire on background texture patches near the cucumber edge. Mitigation: OBB detections outside the cucumber mask boundary are clipped — only detections whose centroid falls inside the cucumber pixel mask are accepted. This combines the spatial precision of the cucumber segmentation mask with the simpler OBB detection head for defects.
- This stacked design is intentional: it forces the cucumber model to be the gatekeeper, which is why its NFR target (85 %) is higher than the defect model's (70 %).

---

### Q2e. "Why segmentation for cucumbers but OBB detection for defects? That seems inconsistent."

**Short answer:** The tools are matched to what each criterion's standard actually measures. Colour analysis requires surface fractions → segmentation. Defect analysis requires absolute dimensions (length in cm, area in cm²) → OBB. Using the same tool for both would be the inconsistent choice.

**The reasoning**

**1. The standard uses different measurement paradigms for different criteria.**

| Criterion | FFV-26 tolerance language | Correct measurement tool |
|---|---|---|
| Colour | "not more than 1/10 of the surface yellow" — surface fraction | Segmentation + pixel % ✓ |
| Curvature | "≤ 10 mm bend per 10 cm length" — dimensionless ratio | Skeleton + RMS/chord ✓ |
| Scars | "healed skin blemishes" — total area "not exceeding 4 cm²" — absolute area | OBB area in cm² ✓ |
| Rots | "free from decay" — categorical rejection | Binary OBB presence detection ✓ |

**2. Cucumber segmentation is required by three downstream analyses, not just one.**
The cucumber model uses YOLOv11-seg because the pixel mask feeds three independent modules: (i) the skeleton is extracted from the binary mask for curvature analysis; (ii) HSV percentages are computed inside the mask boundary for colour analysis; (iii) the mask is used as the denominator when computing colour fractions. Without a pixel mask, all three analyses break. For cucumbers, segmentation is not overhead — it is load-bearing infrastructure.

**3. For defects, the pixel mask provides the wrong measurement unit.**
A pixel mask of a scar gives defect area in pixels. That pixel area must be divided by total cucumber pixels to give a surface fraction — but FFV-26 specifies scar tolerances in cm² (absolute area), not as a fraction of the cucumber surface. Pixel-percentage cannot be directly compared against the standard's 4 cm² threshold without assuming a known cucumber size and converting twice (pixels → fraction → cm²), introducing two sources of error. OBB area × mm²/pixel² gives cm² directly in one step via the Astra depth scale.

**4. Touching cucumbers: segmentation is still used for cucumber detection.**
The cucumber model remains a segmentation model — so touching cucumbers are still separated at the pixel level. The defect model runs on the per-cucumber ROI (already isolated by the cucumber mask), so defects are always analysed in a clean, single-object context. There is no touching-objects ambiguity for defects.

**5. The literature distinguishes detection vs segmentation by measurement need, not by convention.**
Liu et al. (2025) chose YOLO-*seg* for disease analysis because they needed pixel-level lesion boundaries. But for cucumber defects that are graded by length and area, OBB detection provides sufficient measurement fidelity. The correct question is always: "What does the standard require me to measure?" — not "What is the most sophisticated available tool?"

**One-liner to memorise:** *"Segmentation for cucumbers because the mask feeds colour, curvature, and defect ROI isolation — three things. OBB for defects because FFV-26 specifies defect tolerances in cm and cm², and OBB gives exactly those dimensions after depth calibration. The tool matches what the standard measures."*

---

### Q2f. "You're using bounding boxes for defects. Earlier arguments defended segmentation by saying bounding boxes can't measure surface area. Aren't you contradicting yourself?"

**Short answer:** No — the defence was about the *wrong criterion*. Surface fractions are required for colour analysis, and the colour module still uses segmentation. FFV-26 does not specify defect tolerances as surface fractions. The contradiction is with the original design's misapplication of colour-grading metrics to a dimension-graded criterion — the OBB switch corrects that.

**The reasoning**

The original defence — "detection gives a box; the food standard requires a percentage; only segmentation gives me both" — is a correct statement for **colour analysis**. UN/ECE FFV-26 §IV.A explicitly specifies colour tolerance as surface fractions ("not more than 1/10 of the surface yellow"). That is why the colour module still uses segmentation + HSV pixel counting. That argument stands, and nothing about the colour module has changed.

The original defence does **not** hold for **surface defect analysis**, because FFV-26 does not specify defect tolerances as surface fractions. It specifies them as:
- Scar/scratch: maximum individual length (cm) and maximum total area (cm²)
- Rot: binary presence/absence — categorical rejection for all classes

The original design incorrectly applied the colour-grading metric (surface fraction) to a dimension-graded criterion. That was a category error — importing the measurement paradigm from one standard clause into another where it does not apply. OBB corrects this. The self-contradiction is not in the switch; it is in the original design.

Each criterion now uses the measurement instrument that **its own FFV-26 clause** requires:

| Criterion | FFV-26 clause language | Measurement | Module |
|---|---|---|---|
| Colour | "not more than 1/10 of the surface yellow" | Surface fraction (%) | Segmentation ✓ |
| Curvature | "≤ 10 mm bend per 10 cm length" | Dimensionless ratio (mm/mm) | Skeleton RMS ✓ |
| Scars | "total area not exceeding 4 cm²" | Absolute area (cm²) | OBB ✓ |
| Rots | "free from decay" | Binary presence/absence | OBB ✓ |

**Supporting literature — Golzar et al. (2024):** Golzar's CNN-GAP achieves 94.14% classifying cucumbers as defective, but cannot say how long the scratch is. OBB detection produces the same classification *and* the dimensional measurement the standard requires — it is strictly more capable than Golzar's approach, not less.

**Supporting literature — Mia et al. (2021):** Mia demonstrated that binary presence/absence detection achieves 93.23% for produce disease recognition. For rots — where the standard's own rule is binary ("any rot = reject") — binary OBB detection is exactly the correct operationalisation, validated by the literature at high accuracy.

**One-liner to memorise:** *"Surface fractions are required for colour; the colour module stays segmentation-based. Absolute dimensions are required for defects; OBB provides those. Each module now uses the measurement unit its own clause of the standard specifies."*

---

### Q3. "Why three criteria — curvature, colour, defects? Why not also size, length, or weight?"

**Short answer:** Because those three are exactly what the international cucumber grading standard (UN/ECE FFV-26) uses for visual quality classification. Length and weight are physical measurements, not visual ones.

**The reasoning**

- The UN/ECE FFV-26 standard defines cucumber quality based on **shape (curvature), colouring, and surface condition (defects)** — the three I chose.
- Length and weight require physical sensors (calipers, scales) or precise depth calibration. I can derive them later from the mask, but they were not the visual-quality criteria the literature flagged as the *gap*.
- The slide's literature gap is "no unified system using **multiple visual criteria**" — adding non-visual criteria would muddle the contribution.
- This is also why the manual grading slide shows exactly these three: it is what real workers actually inspect.

---

### Q4. "Why use a rule-based grader instead of training a machine-learning classifier on top of your three features?"

**Short answer:** Because a rule-based grader is auditable, aligned with the food standard itself, and doesn't need thousands of labelled grades I don't have.

**The reasoning**

- The international standard (UN/ECE FFV-26) **itself uses veto rules** — e.g., "if discolouration exceeds 1/5 of the surface, downgrade to Class III". I'm matching the structure of the standard, not inventing a new one.
- An ML grader would need thousands of human-graded cucumber labels to learn the same rules. I do not have that data in FYP 1.
- A rule-based grader can be re-tuned by adjusting one threshold; an ML grader needs full retraining.
- Most importantly, a panellist (or a farmer) can manually reproduce my grade with a calculator. That transparency is the whole point of "traceability" in the problem statement.

---

### Q5. "How robust is your colour analysis to different lighting conditions? What if the camera is in shadow or under fluorescent light?"

**Short answer:** I use HSV because it separates colour from brightness, and I built in a glare reject so unreliable images don't get graded.

**The reasoning**

- **HSV instead of RGB:** in RGB, a green cucumber under dim light and a green cucumber under bright light look numerically different. In HSV, the *hue* (colour identity) stays the same — only the *value* (brightness) changes. So my green/yellow decision is largely brightness-independent.
- **Glare reject:** if more than 40 % of the cucumber's surface is overexposed (specular reflection), I reject the image and ask for a re-capture. This stops the system from grading garbage data.
- **Controlled environment:** the testing protocol (Module 3) uses controlled lighting to begin with. Real-world deployment would need a light hood — this is standard practice in industrial graders.
- **Training-time mitigation:** YOLO was trained with HSV-jitter augmentation, so the model already saw variations in hue, saturation, and value during training.

---

### Q6. "Why HSV and not CIELAB? CIELAB is perceptually uniform — more aligned with how humans see colour."

**Short answer:** CIELAB matters when you need to discriminate between many subtly different colours. I only need to separate green from yellow — HSV's hue axis already separates them clearly.

**The reasoning**

- CIELAB's main advantage is *perceptual uniformity* — equal numerical distances feel like equal colour differences to humans. This matters when the colour distinctions are subtle. Nuraini et al. (2023) used *both* CIELAB and HSV together with LDA for six tomato ripeness stages (Mature Green → Breaker → Turning → Pink → Light Red → Red Ripe), achieving 88.19%. They needed two colour spaces because the Breaker-to-Turning transition looks visually near-identical — differing only in saturation balance. For six stages, CIELAB's precision is essential.
- I have only **two classes** (green and yellow) that sit approximately 70° apart on the hue axis. HSV alone provides the same discriminative power Nuraini needed *two* spaces to achieve.
- HSV is also computationally cheaper, which matters for real-time inference.
- **Honest fallback:** if Module 3 calibration shows CIELAB performs better on real data, switching colour space is a one-line change. The methodology — adaptive zone-based thresholding — works in any colour space.

---

### Q7. "How did you decide your curvature thresholds? Why 3 % for straight and 15 % for crooked?"

**Short answer:** They come from the international cucumber standard's bend tolerance. Class I cucumbers are allowed roughly 1 cm bend per 10 cm length, which corresponds to about 3 % deviation.

**The reasoning**

- Codex Alimentarius STAN 184-1993 and UN/ECE FFV-26 specify that a Class I cucumber should bend less than approximately **10 mm per 10 cm of length**. As a dimensionless ratio that is **0.10 / 1.0 = 10 %** of length, but using RMS (which averages the deviation, not maximum) the equivalent is approximately 3 %.
- The 15 % threshold for "crooked" is the standard's tolerance limit for Class II — anything beyond that is rejected (Class III / out-of-grade).
- **Literature validation of the method:** Clement et al. (2013) applied the same chord-based curvature principle to classify 360 Dutch cucumbers against the European equivalent of this same standard, achieving **99 % accuracy** — versus only 84 % for the ellipsoid approximation method. Their work validates that chord-based geometric metrics are the correct operationalisation of the standard's own language, and that simple geometric deviation outperforms more complex fitting methods. My skeleton-chord RMS is a direct algorithmic descendant of that validated approach.
- **Literature validation of the metric choice:** Kashyap et al. (2022) compared tortuosity index, average absolute-curvature, RMS-curvature, and squared-derivative-curvature on 127 patient-specific coronary geometries. RMS curvature showed the strongest correlation to the geometric property of interest (R² = 0.093–0.164), while the simpler tortuosity index showed *no significant correlation* (p = 0.86). This independently confirms that RMS-based curvature measures are more meaningful than ratio-based alternatives.
- These are stated openly in the methodology as *theoretical placeholders* mapped to the standard. Empirical calibration against human-labelled cucumbers is Module 3 (FYP 2).
- The contribution is the **metric itself** (RMS deviation over chord length, which is scale-invariant) — not the specific cut-off numbers.

---

### Q8. "How do you handle the variability of cucumber shapes and varieties? Your dataset has cucumbers from many sources."

**Short answer:** Heavy data augmentation during training, and the methodology is shape-agnostic — I measure deviation from straight, not match a template.

**The reasoning**

- My dataset combines **Roboflow + Mendeley + Google** sources to get cucumbers in different angles, lighting, varieties, and stages. That diversity is actually a *feature*, not a bug — it forces the model to generalise.
- I use heavy YOLO augmentation: mosaic, mixup, copy-paste, HSV jitter, rotation up to 10 °, scaling. The model sees thousands of synthetic variations of each cucumber.
- For curvature, I do not assume a specific cucumber shape — I just measure how much the centreline bends relative to its endpoints. This works for *any* elongated convex object: gherkins, slicers, English cucumbers.
- For colour, I use **percentage of yellow surface**, not absolute pixel counts. So a small Japanese cucumber and a long English cucumber are graded on the same scale.

---

### Q9. "Why do segmentation instead of just classification? Segmentation is more expensive."

**Short answer:** Because I need the *mask*, not just the label. The mask feeds every downstream analysis.

**The reasoning**

- Classification gives one label per image — "cucumber present" or "not present". It tells me nothing about *where* the cucumber is.
- Segmentation gives me the cucumber's exact pixel boundary. That mask is then used to:
  1. **Crop a clean ROI** without background.
  2. Compute the **centreline (skeleton)** for curvature.
  3. Compute the **surface area** and the **yellow/green percentages** for colour.
  4. Compute the **defect area as a fraction of the cucumber area** (not the image area).
- Without segmentation, all the downstream measurements get contaminated by background pixels — the green leaf behind the cucumber would be counted as part of the cucumber.
- Yes it is more expensive, but everything in the pipeline depends on it. It is the foundation, not an optional extra.

---

### Q10. "Why Waterfall methodology? Agile is the standard for software projects today."

**Short answer:** Because the project has a **hard dependency chain** — I cannot start the next stage until the previous one is finished. That is exactly what Waterfall is for.

**The reasoning**

- I need the **dataset** before I can train the **model**.
- I need the **model** before I can build the **analysis modules**.
- I need the **analysis modules** before I can build the **grading rules**.
- I need the **grading rules** before I can connect to the **robotic arm**.
- Agile is great when requirements change frequently, but my requirements are fixed by the food standard. There is nothing to iterate.
- Waterfall is also the cleanest narrative for an FYP report: requirements → design → implementation → testing → deployment maps directly onto the chapters.

---

### Q11. "Your literature review says the gap is 'lack of multi-criteria fusion'. But you are combining three separate models with rules — that is not novel. Anyone can fuse models with rules."

**Short answer:** The novelty is not the *act* of fusing — it is the specific *design* of how the fusion mirrors the international standard and produces an auditable grade.

**The reasoning**

- All the cited literature picks **one** criterion — and excels at it: Liu et al. (2024) mass prediction (MassNet, MAPE 3.9%, 93% grading efficiency); Liu et al. (2025) disease detection (YOLO-Cucumber, 93.8% mAP@50 at 218 FPS); Golzar et al. (2024) shape classification (CNN-GAP, 94.14% accuracy); Nuraini et al. (2023) colour ripeness (CIELAB+HSV+LDA, 88.19%); Clement et al. (2013) curvature (snake algorithm, 99% accuracy); Mia et al. (2021) disease recognition (MobileNetV2, 93.23%).
- None combine **all three visual criteria** (curvature + colour + defects) into a unified grade.
- My fusion is not arbitrary — it mirrors UN/ECE FFV-26's own veto logic ("any one disqualifying defect downgrades the produce").
- The contribution is the *system design*: showing that the food standard's grading logic can be operationalised by combining a detector, three analysis modules, and a rule-based fuser, with full traceability of the grade back to the underlying measurements.

---

### Q12. "Your dataset is too small. How do you justify training on just ~1400 images for cucumber and ~280 for defects?"

**Short answer:** I use transfer learning and heavy augmentation, which is exactly what is recommended for small agricultural datasets. The model also converged without overfitting.

**The reasoning**

- **Transfer learning:** YOLOv11 starts from COCO-pretrained weights. The backbone already knows what edges, textures, and shapes look like — I only fine-tune the head on cucumbers. That dramatically lowers the data requirement.
- **Heavy augmentation:** mosaic + mixup + copy-paste + HSV jitter + rotation. Each training image becomes effectively dozens of synthetic samples.
- **Evidence of no overfitting:** my training and validation loss curves track each other smoothly — no upward divergence. Early stopping was configured (patience 40) and was *not* triggered.
- For the defect model specifically, I acknowledge the dataset is below the Ultralytics 200-per-class guideline. Mitigation: class-balanced sampling and reporting per-class precision/recall, not just average mAP. Expanding the dataset is documented as future work.
- **Literature scale comparison:** Mia et al. (2021) trained on 525 original cucumber images, augmented to 4,200, achieving 93.23% with MobileNetV2 for 7-class disease recognition. Liu et al. (2025) trained YOLO-Cucumber on 4,740 images for 5-class disease detection. These papers establish that ~4,000–5,000 augmented images are the norm for agricultural classification tasks. My 1,400 cucumber images — for the much simpler task of *single-class* detection on a clean tray — is well within the validated range for transfer learning to succeed.

---

### Q13. "What about the colour of yellowish cucumber varieties? Some cucumbers are naturally yellow when ripe and still good to eat."

**Short answer:** My system grades against a *commercial appearance standard*, not edibility. The food standard itself defines "yellow" as a downgrade reason for green-market cucumbers.

**The reasoning**

- UN/ECE FFV-26 covers **green-market cucumbers** — the standard product sold in supermarkets. Yellow indicates over-ripeness for that market.
- Yellow varieties (e.g., lemon cucumbers) are a separate product category with their own market and would need a separate grading standard.
- My system is scoped to the standard green cucumber (the type the collaborator grows). A multi-variety extension is future work.

---

### Q14. "How will your computer vision model know if it is looking at a cucumber and not, say, a zucchini? They look similar."

**Short answer:** Because I trained it on cucumbers only. Any zucchini would either be filtered out by the confidence threshold or, in the worst case, get a wrong grade — but the upstream stakeholder controls what is put on the tray.

**The reasoning**

- In a deployment scenario, the tray is loaded by the farmer or the collaborator — only cucumbers are placed on it. The system does not need to distinguish cucumbers from other vegetables.
- If a zucchini is misplaced, two things happen: (a) YOLO's confidence will likely be low because zucchini was never in training, and the `low_confidence` flag is raised; (b) even if it confidently mis-detects, the curvature and colour analyses will still produce a *measurement*, which a human reviewer can sanity-check via the dashboard.
- A multi-class extension (cucumber vs zucchini vs other) is straightforward but not in scope for FYP 1.

---

## 2. Non-Functional Requirements — Why I Picked These Numbers

The four NFRs in the slides each have a specific number, and the panel *will* ask why. Answers below are kept short.

### NFR-1: ≥ 80 % grading accuracy vs manual grading

**Short answer:** "Because even human graders don't agree with each other more than ~ 85 % of the time, and because errors from three criteria stack up."

- Studies on manual produce inspection report two trained human graders only agree on the same fruit/vegetable around **80–90 % of the time**. So if my labels themselves are only 85 % consistent, I cannot honestly promise the AI will be higher than that.
- My system grades on **three things at once**. Even if each one is 93 % accurate alone, the combined accuracy is roughly **0.93 × 0.93 × 0.93 ≈ 80 %**. So 80 % is what is mathematically realistic when fusing three criteria.
- Single-criterion papers (Mia 93 %, Liu 93 %) are not a fair comparison because they only judge one thing.

**One-liner to memorise:** *"Humans themselves only agree 85 % of the time, and combining three criteria multiplies the error — 80 % is the honest target."*

---

### NFR-2: ≥ 85 % mAP@50 for cucumber segmentation

**Short answer:** "Because a cucumber is a big, single-class object on a clean tray — that's an easy detection task, so 85 % is the *minimum* I should accept, not a stretch goal."

- Single-class fruit segmentation papers (apple, tomato, cucumber) report **88–95 % mAP@50**. Setting my floor below 85 % would mean accepting a model worse than the literature already shows is achievable.
- My colour and curvature analysis **runs inside the mask**. If the mask is loose, background pixels contaminate the green/yellow percentages. 85 % is the minimum that keeps the downstream analysis trustworthy.

**One-liner to memorise:** *"Cucumber on a tray is an easy detection task, and the mask feeds everything downstream — 85 % is the lowest mAP I can accept without breaking the analysis."*

---

### NFR-3: ≥ 70 % mAP@50 for defect segmentation

**Short answer:** "Because defects are way harder than the whole cucumber — small patches, weird shapes, much less data — so I dropped the target by 15 %."

- Defects are hard for three reasons: they are **small**, they have **irregular shapes**, and I only have **~ 280 images** across two classes.
- Standard rule of thumb in COCO benchmarks: small-object mAP is roughly **15–30 % lower** than large-object mAP. So if cucumber target is 85 %, defect target around 70 % is consistent with that gap.
- Golzar et al. (2024) hit 94.14% on defects, but that was *classification* (a label per image), not *segmentation*. Segmentation is strictly harder because the model must also localise and delineate the defect pixels.
- **Direct benchmark — Paewboontra & Nimsuk (2024):** Two-class defect segmentation (acceptable: scratches/scars; damaging: rots/bruising) on 917 rose apple images — the most structurally analogous published result. Best defect F1 = **0.51** with Mask R-CNN after anchor optimisation; YOLOv5-seg exceeded that by 23.98%. Even after YOLOv5 improvement, this suggests achievable defect segmentation in the range of **0.62–0.65** on 917 images. My dataset is only ~280 images (~30 % of theirs). Setting 70% as a target — above their best result — already assumes meaningful YOLOv11 architectural improvements over YOLOv5.

**One-liner to memorise:** *"Defects are smaller, weirder, and have 5× less data than the whole cucumber. The closest published benchmark achieved ~0.63 on 917 images. My 70% target is above that benchmark — it is ambitious, not lenient."*

---

### NFR-3 Supplemental: "You revised the defect mAP target from 0.75 to 0.70. Why did you lower it?"

**Short answer:** The revision was driven by a more rigorous reading of the literature. 0.75 was a 10-point drop from NFR-2 (0.85) — but the literature shows the actual defect-detection performance gap is structural and much larger. **The revision reflects evidence, not lowered ambition.**

**The reasoning**

An initial 10-point gap (0.85 → 0.75) was based on the general intuition that defects are harder than the whole fruit. After reviewing the literature properly, particularly Paewboontra & Nimsuk (2024), the true performance gap is far larger:

| Metric | Paewboontra & Nimsuk (2024) result |
|---|---|
| Whole-fruit (skin) detection | F1 ≈ **1.0** |
| Surface defect detection (same model, same dataset, 917 images) | F1 ≈ **0.51** (Mask R-CNN) / ~0.63 (YOLOv5-seg after +23.98%) |
| Observed gap | **~37–50 percentage points** |

This is on a dataset of 917 images — **3.3× larger than mine (~280 images)**. Setting NFR-3 at 0.75 would mean expecting only a 10-point gap when the literature demonstrates a 37–50-point gap on a dataset three times bigger. That target would be inconsistent with published evidence — aspirational, not engineering.

**Why 0.70 specifically?**
- 0.70 is above the ~0.63 F1 achieved by YOLOv5-seg in Paewboontra, meaning it requires real improvement — not a trivially achievable floor.
- YOLOv11 is substantially stronger than YOLOv5 in small-object detection: the DCN (Deformable Convolution) and P2 small-target layer demonstrated in Liu et al. (2025) specifically address the irregular, small-footprint lesion shapes that drove Paewboontra's low defect F1. Achieving above the YOLOv5 benchmark is therefore a reasonable expectation.
- The 15-point gap between NFR-2 (85%) and NFR-3 (70%) is already **conservative relative to the 50-point gap** in the literature. I am being more optimistic than the data strictly warrants — which is the appropriate posture for a proof-of-concept with a committed improvement plan.

**One-liner to memorise:** *"0.75 assumed a 10-point gap. The closest published benchmark shows a 50-point gap on 3× more data. The revision to 0.70 was required by the literature — 0.75 would have been a fabricated number with no empirical basis."*

---

### NFR Metric Defense: "Why mAP@50 and not mIoU (mean Intersection over Union)? mIoU is the standard metric for segmentation."

**Short answer:** mIoU is the correct metric for **semantic** segmentation. mAP@50 is the correct metric for **instance** segmentation. My task requires detecting separate instances — so mAP@50 is correct, not mIoU.

**The reasoning**

**mIoU measures pixel labelling, not instance detection.**
mIoU asks: "For each class, what fraction of ground-truth pixels did I label correctly?" It is the right metric for scene parsing (e.g., label every pixel as road / sky / pedestrian) — tasks where there is no concept of "individual objects." It does not care whether two touching cucumbers are fused into one blob or separated as two instances, as long as the pixels are labelled "cucumber."

**My task is instance segmentation — it requires separating individual objects.**
When three cucumbers touch on a tray, I need three separate masks so I can run independent curvature, colour, and defect analysis per cucumber. A model that outputs one fused cucumber blob would be useless for my pipeline, but would score near-perfectly on mIoU — because all cucumber pixels are correctly labelled. mAP@50 penalises this: each predicted instance must match a ground-truth instance at IoU ≥ 0.5. A fused blob scores 0 for the two instances it merges.

**mIoU is misleading for small, sparse defects.**
For the defect task: if 98 % of cucumber pixels are healthy and 2 % are defective, a model that always predicts "healthy" achieves mIoU ≈ 49 % (99 % correct for the healthy class, 0 % for the defect class, averaged). This is deceptively high for a model that detects nothing. mAP@50 correctly reports this model's Average Precision as 0 % for the defect class, because it detects zero instances.

**mAP@50 is the consensus metric for this task class across the entire literature review.**
- Liu et al. (2025): **93.8 % mAP@50** for cucumber disease detection
- Paewboontra & Nimsuk (2024): F1 at IoU threshold — equivalent to single-class mAP@50
- The Ultralytics YOLOv11-seg training framework reports mAP@50 as its primary benchmark — using a different metric would make my results non-comparable to the published literature and to the framework's own validation output

**One-liner to memorise:** *"mIoU is for semantic segmentation — it would reward a model that fuses all cucumbers into one blob. mAP@50 is for instance segmentation — it penalises any missed separation. My pipeline needs instances, so mAP@50 is the correct metric."*

---

### NFR-4: ≤ 15 s to output 6-DOF sorting action

**Short answer:** "Because the vision part is fast (under 1 second), but the **physical arm motion itself** takes 5–10 seconds for a student-built 6-DOF arm. 15 s is a realistic ceiling, not a stretch."

| Stage | Roughly how long | Why |
|---|---|---|
| YOLO + analyses | < 0.5 s | Fast vision pipeline |
| Planning (MoveIt) | 1–3 s | Standard for 6-DOF inverse kinematics |
| Physical arm movement | 5–10 s | Custom arm, safe joint speeds |
| ROS messaging overhead | ~ 2 s | Real-world buffer |
| **Total** | **~ 8–15 s** | |

- Anything under **5 s** would require industrial SCARA arms — I don't have that hardware.
- Anything over **20 s** would make throughput so low it's not worth automating.

**One-liner to memorise:** *"Vision is fast; the arm itself is what takes time. 5–10 seconds for a student-built 6-DOF arm is realistic, and 15 s gives me the safe ceiling."*

---

## 3. Literature Defense Arsenal — All Seven Papers

Each paper in the literature review is a weapon. Know what it found, what decision it defends, and which panellist is likely to ask about it.

---

### 3.1 Clement et al. (2013) — *Active Contour Algorithm for Cucumber Classification*
**Journal:** Computers and Electronics in Agriculture | **File:** `Active contour.md`

| | |
|---|---|
| **What it found** | Snake (active contour) algorithm achieved **99% accuracy** classifying 360 Dutch cucumbers by curvature+length against European UN/ECE regulations. Ellipsoid approximation only got 84% (2% serious errors). |
| **Key mechanism** | Chord-based axis: iteratively refines a centreline, measures how far it deviates from the straight chord. |
| **Defends** | Why curvature is measured with a chord-based method; why the metric is an RMS deviation; why the international food standard can be operationalised geometrically. |
| **Use against** | "Why not polynomial fitting?" (Clement showed chord > ellipsoid by 15 points); "Are your thresholds validated?" (Clement validated the same European threshold on real cucumbers at 99%). |

---

### 3.2 Kashyap et al. (2022) — *Accuracy of Vascular Tortuosity Measures*
**Journal:** Scientific Reports | **File:** `RMS.md`

| | |
|---|---|
| **What it found** | Compared 4 tortuosity metrics on 127 coronary arteries. Average absolute-curvature and RMS-curvature predicted low shear stress (R² = 0.10–0.23, p < 0.001). Tortuosity index — the most popular metric — showed **no significant correlation** (p = 0.86). |
| **Key mechanism** | Mathematical comparison of curvature-based vs ratio-based metrics against a ground-truth geometric property. |
| **Defends** | Why RMS curvature is used instead of simpler ratio metrics; why curvature-based measures are more meaningful than tortuosity index. |
| **Use against** | "Why RMS and not a simpler ratio?" (Kashyap showed tortuosity index failed; RMS and absolute curvature succeeded); "Is this mathematically justified?" (peer-reviewed domain comparison, n=127). |

---

### 3.3 Nuraini et al. (2023) — *Tomato Ripeness Detection Using CIELAB and HSV*
**Journal:** Building of Informatics, Technology and Science | **File:** `CIELAB and HSV.md`

| | |
|---|---|
| **What it found** | LDA classifier using both CIELAB and HSV features achieved **88.19%** on 6 tomato ripeness classes (480 images, 70/30 split). Each class had unique precision/recall — "Turning" and "Pink" stages were hardest to distinguish. |
| **Key mechanism** | RGB → CIELAB (thresholding) → HSV (colour feature extraction) → LDA classifier. |
| **Defends** | Why HSV alone is sufficient for this project (only 2 classes vs their 6); why CIELAB is overkill when hue separation is large; inspiration for multi-zone HSV gating. |
| **Use against** | "Why not CIELAB?" (Nuraini needed *both* for 6 classes; I have 2 — HSV alone matches the discriminative power); "Is HSV a valid method?" (yes, validated in peer-reviewed agricultural produce work). |

---

### 3.4 Liu et al. (2024) — *Machine Vision-Based Cucumber Quality Grader*
**Journal:** Foods (MDPI) | **File:** `Machine Vision-Based.md`

| | |
|---|---|
| **What it found** | Fixed-tray conveyor grader with MassNet (CNN + Cross-Stage Partial Connections) predicts cucumber mass from top-view RGB. MAPE 3.9%, RMSE 6.7g. Online grading efficiency **93%** at 60 pcs/min. Outperformed AlexNet, MobileNet, ResNet. |
| **Key mechanism** | Mass prediction only — weighs cucumber visually from above; no shape or surface analysis. |
| **Defends** | Literature gap (Liu graded by mass only, no curvature/colour/defect); benchmark for grading efficiency; design inspiration for fixed-tray (non-damaging) conveyor mechanism. |
| **Use against** | "Commercial systems already do this — what's your novelty?" (Liu's system grades mass only; mine grades all three visual criteria with standards traceability); "Can your system match industrial speed?" (context: Liu used industrial hardware with a flap sorter, not a 6-DOF arm). |

---

### 3.5 Mia et al. (2021) — *Cucumber Disease Recognition Using ML and Transfer Learning*
**Journal:** Bulletin of Electrical Engineering and Informatics | **File:** `Disease recognition.md`

| | |
|---|---|
| **What it found** | Compared traditional ML (RF: 89.93%) vs CNN transfer learning (MobileNetV2: **93.23%**) for 6 cucumber diseases. 525 original images augmented to 4,200. k-means + GLCM features for ML; full CNN fine-tuning for transfer learning. |
| **Key mechanism** | Demonstrates that transfer learning consistently outperforms classical ML pipelines on limited agricultural datasets. |
| **Defends** | Why transfer learning is used (not traditional ML); that 1,400 augmented images is a viable dataset scale; CNN architecture comparisons. |
| **Use against** | "Why not classical ML?" (Mia showed TL beats RF by 3.3 points on the same task); "Your dataset is too small" (Mia's dataset was even smaller at 525 original images and still hit 93%). |

---

### 3.6 Golzar et al. (2024) — *Deep CNN with Global Average Pooling for Cucumber Classification*
**Journal:** Journal of Food Processing and Preservation | **File:** `Deep CNN Model.md`

| | |
|---|---|
| **What it found** | CNN-GAP (Global Average Pooling) achieved **94.14%** classifying cucumbers into straight/curved/defective — outperforming CNN-FCL (93.23%) and InceptionResNetV2 (91.38%). 820 field-harvested images, 70/20/10 split. |
| **Key mechanism** | Classification — outputs one label (straight/curved/defective) per cucumber image. No area measurement, no surface fraction, no defect localisation. |
| **Defends** | Why segmentation is better than classification for this project (Golzar can say "defective"; I can say "12.4% defect area — Grade C because it exceeds 10% threshold"); confirms CNN accuracy ceiling on this task. |
| **Use against** | "Why not use a CNN like Golzar?" (Golzar cannot measure defect area fraction — essential for standards compliance); "Is 94% the best you can get?" (Golzar is the ceiling for classification; my segmentation adds measurement capability on top of detection). |

---

### 3.7 Liu et al. (2025) — *YOLO-Cucumber: Disease Detection in Complex Environments*
**Journal:** BMC Plant Biology | **File:** `Deep learning.md`

| | |
|---|---|
| **What it found** | YOLO-Cucumber (YOLOv11n-based) detects 5 cucumber disease types at **93.8% mAP@50 at 218 FPS**. Innovations: Deformable Conv (DCN) for irregular lesions, P2 small-target layer, Target-aware Loss, Channel Pruning (CPBN). Dataset: 4,740 images, 8:1:1 split. |
| **Key mechanism** | Disease detection in complex greenhouse backgrounds — multiscale, occluded targets, lighting variation. |
| **Defends** | YOLOv11 as a validated, peer-reviewed choice for agricultural visual detection; precedent for YOLO in cucumber-specific tasks; CPBN and DCN as known enhancement strategies if defect model underperforms. |
| **Use against** | "Is YOLOv11 validated for agricultural use?" (Liu 2025 used YOLOv11n as baseline and validated it against 10+ comparison models); "Your defect model is small — what if it underperforms?" (Liu's paper shows DCN and P2 layer specifically improve small-target, early-lesion detection — documented enhancement path). |

---

---

## 4. Literature Inspiration Map — What Each Paper Made Me Do Differently

This table is for self-preparation: knowing *why* each paper is in the literature review, not just *that* it is there.

| My design decision | Inspired / validated by | What the paper proved |
|---|---|---|
| Chord-based skeleton RMS for curvature | Clement et al. (2013) | Chord method beats ellipsoid by 15 points; geometrically faithful to the standard |
| RMS metric over tortuosity ratio | Kashyap et al. (2022) | Tortuosity index has p=0.86 (insignificant); RMS curvature has p<0.001 |
| HSV over CIELAB for colour | Nuraini et al. (2023) | CIELAB was needed for 6-class problems; for 2 classes, HSV alone is sufficient |
| Two-zone adaptive HSV gate | Nuraini et al. (2023) | Inspiration: their multi-threshold approach to handle ambiguous ripeness boundaries |
| Transfer learning over classical ML | Mia et al. (2021) | TL (93.23%) consistently outperforms RF (89.93%) on agricultural small datasets |
| YOLOv11 as the detection backbone | Liu et al. (2025) | YOLOv11n validated for cucumber-specific agricultural visual tasks, 93.8% mAP |
| OBB detection over classification for defects | Golzar et al. (2024) | CNN-GAP gives a label; cannot give defect *length or area* — but the standard needs absolute dimensions (cm, cm²) |
| Three visual criteria in fusion | Entire LR (gap) | Every paper covers exactly one criterion — the gap is their *combination* into an auditable grade |
| Fixed-tray, damage-free mechanism concept | Liu et al. (2024) | Fixed tray design prevented skin damage during grading at 60 pcs/min |
| Conservative Grade C default on failure | Mia et al. (2021) | Transfer learning pipelines have failure modes; conservative defaults protect food safety |

---

## 5. Vulnerability Map by Panellist

### 5.1 Dr. Woo Chaw Seng — likely angles

His expertise is image processing, classical CV, and colour features. He will probe the methodology choices around colour, curvature, and learning.

| # | Likely question | Defence (one-liner) |
|---|---|---|
| W1 | "Why HSV not CIELAB?" | HSV is enough when classes are well-separated by hue; CIELAB is overkill for a two-class problem. Nuraini (2023) needed both only for six-class tomato ripeness. |
| W2 | "How are thresholds calibrated?" | They are placeholders aligned to UN/ECE FFV-26 percentages; empirical calibration is Module 3. The contribution is the *metric*, not the numbers. |
| W3 | "Why skeletonisation for curvature?" | Deterministic, fast, robust to small mask noise because I take the *longest path* through the skeleton — short branches from surface bumps are ignored. |
| W4 | "Why RMS deviation, not maximum or area?" | RMS captures sustained bending; maximum is too sensitive to a single pixel; area requires assuming a smooth bend. Kashyap (2022) showed tortuosity index has p=0.86 (insignificant); RMS has p<0.001. |
| W5 | "Why rule-based grading not ML?" | Auditable, aligned with the food standard's own veto logic, and doesn't need thousands of labelled grades I don't have. |
| W6 | "Your dataset is too small." | Transfer learning from COCO + heavy augmentation. Loss curves show no overfitting. Mia (2021) achieved 93% from 525 original images. |
| W7 | "How robust to lighting variation?" | HSV separates colour from brightness; glare reject filters out unreliable frames; training used HSV-jitter augmentation. |
| W8 | "Why segmentation not classification?" | Need the mask for downstream analysis — area %, centreline, defect ratios. Classification gives a label but no measurement. Golzar (2024) is the ceiling for classification — can't measure defect area fraction. |
| W8b | "Why segmentation for cucumbers but OBB for defects?" | Cucumber segmentation feeds colour, curvature, and defect ROI — three analyses need pixel masks. Defect OBB is correct because FFV-26 specifies defect tolerances as absolute dimensions (cm, cm²) and rot as binary presence — not surface fractions. Different criteria, different tools. |
| W9 | "What about cucumber variety differences?" | Methodology is shape-agnostic (deviation from straight) and uses percentages (surface fractions), so it generalises across sizes. |
| W10 | "Why YOLOv11 specifically over Mask R-CNN or DETR?" | YOLO balances speed, accuracy, and small-dataset friendliness. Mask R-CNN is slower; DETR needs much more data; U-Net is semantic-only. |
| W11 | "Why machine vision for curvature/colour, not a CNN classifier?" | For measurement tasks, classical CV implements the standard directly. Golzar's 94% CNN classifies shape but can't say '8mm per 10cm — Class I.' My skeleton method can. |
| W12 | "Why mAP@50 not mIoU?" | mIoU is for semantic segmentation; mAP@50 is for instance segmentation. mIoU rewards fusing two touching cucumbers into one blob — mAP@50 penalises it. Entire LR uses mAP@50. |
| W13 | "NFR3 was 0.75 — why lower it to 0.70?" | Paewboontra (2024) shows a 50-point gap between fruit and defect detection on 917 images (3× my dataset). 0.75 assumed a 10-point gap — inconsistent with evidence. 0.70 is already above the published benchmark. |

### 5.2 Dr. Narsimlu Kemsaram — likely angles

His expertise is robotics, autonomous systems, real-world deployment. He will probe whether the methodology survives a real deployment.

| # | Likely question | Defence (one-liner) |
|---|---|---|
| N1 | "Why a robotic arm at all? Why not a flap sorter or chute?" | An arm gives precise placement and is grade-flexible — adding a new grade is just a new pose, not new hardware. Future-proof for value-added products. Liu (2024)'s flap sorter needed fixed hardware per grade; arm adapts in software. |
| N2 | "Why ROS 2 over ROS 1 or custom firmware?" | ROS 2 is the current standard (real-time DDS communication, security, modular nodes), industry is migrating to it, and it lets me develop each component independently. |
| N3 | "How does perception talk to actuation?" | Modular ROS 2 nodes: vision node publishes the grade + 3-D position; arm node subscribes and triggers MoveIt planning. Clean separation. |
| N4 | "Why an Astra depth camera specifically?" | Astra gives RGB + depth in one device (needed for 3-D pick coordinates), is widely supported in ROS, and is affordable enough for a student build. |
| N5 | "What about real-world lighting on a farm?" | Module 1 assumes controlled lighting (industry-standard light hood). Outdoor field deployment is out of scope for FYP. |
| N6 | "What if a cucumber moves on the conveyor?" | The methodology is stop-and-grade, not continuous. The cucumber is placed on a tray, imaged, graded, then picked. Conveyor handling is future work. |
| N7 | "Why 6-DOF? Wouldn't 4-DOF be enough for pick and place?" | 6-DOF allows arbitrary cucumber orientation — important because cucumbers are long and may lie at any angle. 4-DOF restricts to vertical pick. |
| N8 | "Throughput comparison with Liu (2024) — they did 2.3 t/hr." | Liu used industrial conveyor + flap sorter, not a 6-DOF arm. Different hardware class. My target is *demonstrable*, not commercial-grade. |
| N9 | "What is the failure mode if the model misses a cucumber?" | Detection-miss → no grading → cucumber recirculates. Safer than misclassification. Conservative grading rules bias toward over-rejection, not over-acceptance. |
| N10 | "How will you scale to multi-cucumber trays?" | Native — YOLO outputs N instance masks per image, each goes through the same analysis pipeline. Tested in slide 28 (multi-cucumber batch). |

### 5.3 General attacks (either panellist)

| # | Likely question | Defence (one-liner) |
|---|---|---|
| G1 | "Is your gap statement still valid?" | Yes — no 2024/2025 paper combines all three visual criteria into a unified, auditable grade tied to an international standard. |
| G2 | "What is your novelty in one sentence?" | A standards-aligned, multi-criteria, auditable cucumber grading system — combining curvature, colour, and defect analysis through a rule-based fuser that mirrors UN/ECE FFV-26 logic. |
| G3 | "Why Waterfall not Agile?" | Hard dependency chain (data → model → analysis → grading → robot); requirements are fixed by the food standard so iteration is unnecessary. |
| G4 | "Defect model is not trained yet. Is your methodology proven?" | The full methodology is proven on the two implemented criteria (curvature + colour). Defect is the same YOLO-seg recipe applied to a second model — well-understood, just pending data completion. |
| G5 | "How do you know your grading rules match real human graders?" | Module 3 validates this empirically. The rules mirror the food standard, which is itself derived from how human graders work. |

---

## 6. Five Sentences to Open the Viva

> "My project develops a multi-criteria computer vision pipeline that grades cucumbers on curvature, colour, and surface defects, then fuses them into an auditable A/B/C grade aligned with UN/ECE FFV-26 and Codex Alimentarius cucumber standards. The three contributions are (i) a scale-invariant curvature metric based on skeleton-and-chord analysis, (ii) an adaptive two-zone HSV gate that resolves the pale-green / faded-yellow ambiguity that single-threshold methods fail on, and (iii) a hierarchical fusion rule that mirrors the food standard's own veto logic. Module 1, the perception pipeline, achieves mAP@50 of 0.953 for cucumber segmentation, exceeding the 85 % non-functional target. The defect segmentation model uses the same YOLO-based methodology and is currently in training. All numerical thresholds in the grading rules are theoretical placeholders aligned with standard percentages — empirical calibration is the deliberate scope of Module 3 in FYP 2."

---

## 7. Honest Limitations to Volunteer

Volunteering limitations is a strong defensive move. It signals theoretical command and pre-empts gotcha questions.

1. **Thresholds are placeholders.** Colour cuts and curvature bands are aligned to the food standard's percentages but not yet empirically calibrated against human-labelled cucumbers.
2. **Defect model is pending.** The dataset is collected and annotated, training is the next scheduled run.
3. **Dataset is heterogeneous.** Mixed sources (Roboflow / Mendeley / Google). Domain shift to the real Astra camera is partially mitigated by augmentation; full proof needs Module 3 testing.
4. **Lighting assumed controlled.** The methodology depends on consistent illumination. Outdoor field deployment is out of scope.
5. **Single cucumber variety.** Scoped to standard green-market cucumbers, not multi-variety.
6. **Rule-based fusion has hard boundaries.** A cucumber right at a threshold may swing between grades. A soft-margin "review" flag is documented future work.
7. **No closed-loop verification.** Once the arm picks a cucumber, the system does not re-check that the right cucumber went into the right bin. Module 2 future work.

---

*Prepared from the slide deck `FYP 1 Viva Slides.pdf` and the panellist profiles in `VIVA_PANELIST_BACKGROUND.md`. Written specifically for an FYP 1 viva where the attacks target methodology choices, not implementation details.*
