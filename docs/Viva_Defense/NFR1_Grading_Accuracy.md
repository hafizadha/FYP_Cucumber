# NFR 1 — Overall Grading Accuracy ≥ 80% vs Human Grader

---

## What This NFR Means

The system's final A/B/C grade assignment must agree with a qualified human grader's decision at least 80% of the time, measured across a representative sample of cucumber images.

**Measurement method (FYP 2):**
1. Work closely with collaborator
2. Present them with the same set of ~100–200 cucumber images.
3. Record their majority-vote grade for each cucumber.
4. Run the pipeline on the same images.
5. Compute: `accuracy = count(pipeline_grade == human_grade) / total_images`

---

## Why 80% Was Chosen

**The human baseline is itself ~80–85%.**

Studies on human sensory evaluation of fresh produce (ISO 11035, Brandt & Bredie, 2020) consistently find that trained graders agree with each other only 80–85% of the time. This is because:
- Grading criteria are defined with numerical tolerances, but the transition zones are visually ambiguous (e.g., is this cucumber "slightly crooked" or "straight"?).
- Human perception of colour saturation and hue shifts varies between individuals.
- Defect size estimation by eye is imprecise.

Setting the target at 80% means: **the system should perform at the level of a well-trained human grader**. Setting it higher (e.g., 95%) would be claiming the system outperforms humans — a claim that would require far more validation data and more sophisticated methods than a student FYP can deliver.

Setting it lower (e.g., 60%) would make the system commercially unviable — no produce market would trust a grader that is wrong 40% of the time.

80% is the **realistic, principled minimum for commercial viability** based on the human inter-rater agreement baseline.

---

## Current Status

**Not yet measured.** The 80% NFR is a FYP 2 milestone. FYP 1 delivers:
- The pipeline architecture and implementation.
- Segmentation validation (mAP@50 = 0.953 — the primary input quality measure).
- Theoretical grounding of the thresholds.

The empirical accuracy test requires a physical sorting setup, a human grader panel, and a labelled ground-truth dataset — all FYP 2 prerequisites.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "You haven't measured your accuracy NFR. How can you claim this is a working grading system?"

**Who asks this:** Either panelist — the most direct attack.

> *"NFR 1 says ≥80% accuracy. You have not tested this. You don't even know if your system achieves 50%. You're presenting a system with an unverified core claim."*

**Defense:**

I am presenting a **proof-of-concept system**, not a production-validated product. The distinction is explicit in the FYP 1 scope.

The 80% NFR is a **design target** — a requirement that the FYP 2 implementation and evaluation phase must satisfy. FYP 1's purpose is to demonstrate that the architecture is sound, that the three analysis modules work correctly, and that the pipeline produces grades that are theoretically aligned with the international standard.

The analogy is a structural engineer designing a bridge: FYP 1 is the design phase (blueprints, material selection, structural calculations). FYP 2 is the build and load-test phase. The engineer does not fail the design review because the bridge hasn't been load-tested yet.

What I can claim for FYP 1: the segmentation accuracy (mAP@50 = 0.953) is the critical upstream measure. Grading accuracy is bounded by segmentation quality — you cannot grade what you cannot see. Exceeding the segmentation NFR by a significant margin (0.953 vs 0.85 target) provides strong evidence that the foundation for accurate grading is in place.

---

### Attack 2 — "Human graders disagree with each other 15–20% of the time. How will you handle cases where human graders disagree on the ground truth label?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"If three human graders give different grades to the same cucumber, which one is 'correct'? Your accuracy measurement assumes there is a ground truth — but there isn't one."*

**Defense:**

This is the fundamental challenge of using human labels as ground truth for a human-perception task.

The evaluation plan handles this using **majority vote** (the grade assigned by ≥2 out of 3 graders) as the ground truth label. Cucumbers where all three graders disagree are excluded from the accuracy calculation or flagged as "ambiguous" — the system's grade on these cannot be meaningfully evaluated against a human consensus.

This is standard practice in computer vision evaluation literature for perceptual tasks (e.g., emotion recognition, medical image diagnosis). The inter-rater agreement rate itself (~80–85%) sets the ceiling on achievable accuracy — the system cannot meaningfully exceed human agreement rates without a more objective measurement instrument.

Longer term (beyond FYP), calibrated physical measurement (ruler-based curvature, colorimeter-based colour percentage) would provide objective ground truth independent of human perception variability.

---

### Attack 3 — "80% accuracy means 1 in 5 cucumbers is misgraded. In a commercial setting, that is unacceptably low."

**Who asks this:** Dr. Narsimlu Kemsaram (commercial deployment perspective).

> *"Commercial sorting lines claim 95%+ accuracy. Your 80% target means throwing away premium cucumbers as Grade B, or letting Grade C cucumbers into Grade A bins. Isn't this commercially unviable?"*

**Defense:**

Commercial systems at 95%+ accuracy are purpose-built industrial platforms with: calibrated multispectral cameras, laser profilometry for 3D shape, years of training data from production environments, and $100,000+ hardware budgets.

The 80% target is appropriate for this system's scope and resources:
1. **Student-built platform** on commodity hardware (USB camera, laptop).
2. **~1,400 image training dataset** vs commercial systems with millions of samples.
3. **Controlled lab environment** — the system is not yet exposed to outdoor variability.

More importantly, 80% is the **inter-rater human baseline** — the system is as accurate as the human graders it is being compared against. Demanding 95% accuracy would require the system to be more reliable than trained human graders, which is a fundamentally different research problem.

FYP 2's validation will establish where the system actually lands. If 80% is achievable, the system is commercially viable as a **decision support tool** (flagging borderline cases for human confirmation) even if not fully autonomous.

---

### Attack 4 — "How will you collect ground truth labels for evaluation? Who are your 'human graders'?"

**Who asks this:** Either panelist — methodology of evaluation.

> *"Finding qualified produce graders to evaluate 100+ cucumbers is not trivial. How exactly will you recruit and standardise your human graders for FYP 2?"*

**Defense:**

The evaluation plan for FYP 2 has three candidate sources for human grader recruitment:

1. **University supervisor and lab members:** Trained on the UN/ECE FFV-26 standard criteria before evaluation.
2. **Pasar Tani / local market contacts:** Experienced produce handlers who grade commercially every day — they provide real-world validity.
3. **Internal calibration training session:** Before grading, all evaluators view the same 20-image calibration set with known expert-assigned grades to align their understanding of the threshold zones.

The graders do not need to be official UN/ECE inspectors — they need to be trained on the same standard the system uses, which I can provide through calibration materials. This is consistent with how human-vs-machine comparison studies are conducted in the food science literature.
