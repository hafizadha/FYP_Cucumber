# Rule-Based Grade Fusion — Veto Logic

---

## How It Works

Grade fusion combines the outputs of three independent criteria modules — curvature, colour, and defects — into a single A/B/C grade for each cucumber.

### Input

| Module | Output | Values |
|---|---|---|
| Curvature Analysis | `CurvatureCategory` | STRAIGHT / SLIGHTLY_CROOKED / CROOKED |
| Colour Analysis | `ColourGrade` | A / B / C |
| Defect Detection | `DefectCategory` | NONE / MINOR / MAJOR / SEVERE |

### A/B/C Grading Narration — What Each Output Means

**Curvature → Grade contribution:**
- `STRAIGHT` (ratio < 3%): Grade A eligible. Within Class I tolerance (≤10 mm/10 cm). No ceiling on final grade from this criterion.
- `SLIGHTLY_CROOKED` (3% ≤ ratio < 15%): Grade B ceiling. Within Class II tolerance only. Grade A ruled out regardless of colour and defect results.
- `CROOKED` (ratio ≥ 15%): Grade C hard veto. Exceeds Class II — categorical reject.

**Colour → Grade contribution:**
- `ColourGrade A` (yellow_pct < 5%): Grade A eligible. Meets Class I colour standard.
- `ColourGrade B` (5% ≤ yellow_pct < 20%): Grade B ceiling. Meets Class II colour standard.
- `ColourGrade C` (yellow_pct ≥ 20%): Grade C hard veto. Exceeds Class II yellowing limit.

**Defect → Grade contribution (post-switch to OBB):**
- `NONE`: No defects detected. Grade A eligible — this criterion places no ceiling on the final grade.
- `MINOR` (max scar ≤ 30 mm AND total area ≤ 200 mm²): Grade B ceiling. Within Class I scar tolerance — cucumber is usable but not premium.
- `MAJOR` (max scar ≤ 50 mm AND total area ≤ 400 mm²): Grade B ceiling. Within Class II scar tolerance — cucumber still passes as standard quality.
- `SEVERE` (any rot detected OR scar > 50 mm OR area > 400 mm²): Grade C hard veto. Rot is a categorical reject (FFV-26 §II.A: "free from decay", no tolerance). Scars beyond Class II limits also reject.

> **Key correction from switch:** The previous design treated `MAJOR` defects as a Grade C veto. Under the OBB switch, `MAJOR` correctly maps to Grade B ceiling — a cucumber with a 4 cm² scar is still Class II quality (Grade B), not a reject. Only `SEVERE` (rot present, or scar beyond Class II dimensions) triggers Grade C.

### Fusion Rules (Veto Logic)

The fusion applies three ordered rules:

**Rule 1 — Grade C (Hard Veto → Reject)**
```
IF  curvature == CROOKED
OR  colour_grade == C
OR  defect_category == SEVERE
THEN grade = C
```
Any single criterion triggering its categorical reject level assigns Grade C regardless of other criteria.

**Rule 2 — Grade A (All-Pass → Premium)**
```
IF  curvature == STRAIGHT
AND colour_grade == A
AND defect_category == NONE
THEN grade = A
```
Only awarded when all three criteria meet Class I (Grade A) standards simultaneously.

**Rule 3 — Grade B (Default → Standard)**
```
ELSE grade = B
```
All remaining combinations — including SLIGHTLY_CROOKED, ColourGrade B, MINOR scars, and MAJOR scars — fall here.

### Grade B Decomposition — What Triggers It

| Scenario | Curvature | Colour | Defect | Grade |
|---|---|---|---|---|
| Slightly bent, otherwise perfect | SLIGHTLY_CROOKED | A | NONE | **B** |
| Perfect shape, slightly yellow | STRAIGHT | B | NONE | **B** |
| Perfect shape, minor scar | STRAIGHT | A | MINOR | **B** |
| Perfect shape, Class II scar | STRAIGHT | A | MAJOR | **B** |
| Slightly bent, minor scar | SLIGHTLY_CROOKED | B | MINOR | **B** |
| All criteria worst non-reject | SLIGHTLY_CROOKED | B | MAJOR | **B** |

### Edge Cases

| Condition | Handling |
|---|---|
| Detection confidence < 0.5 | Flag as "low_confidence"; do not assign grade |
| Missing analysis result (exception in any module) | Conservatively assign Grade C |

---

## Justification for Rule-Based Veto Logic

**1. The rule logic mirrors the international standard's own veto structure.**
UN/ECE FFV-26 is itself a rule-based standard. It defines "Class I" (Grade A equivalent) as requiring ALL criteria to be within Class I tolerances. A single criterion violation automatically drops the cucumber to Class II or III. The veto logic is a direct, faithful implementation of the standard's own reasoning — not an engineering choice imposed on the standard.

**2. Fully auditable and explainable.**
For a food-safety application, a grade must be traceable. An inspector can verify: "Grade C was assigned because colour_grade=C (yellow_pct=23.4%, exceeds 20% threshold)." A black-box ML classifier cannot provide this level of explanability.

**3. No training data required for the fusion layer.**
The grading rules are fixed by the standard. Training a neural network to fuse three criteria would require a large labelled dataset of human-graded cucumbers with known curvature, colour, and defect values — expensive and slow to collect. The rule-based approach is available immediately.

**4. Conservative failure mode is correct for food safety.**
When analysis data is missing (e.g., model exception), the system defaults to Grade C. This is the food-safety-correct behaviour: when uncertain, reject. A system that defaults to Grade A on failure would allow spoiled cucumbers into premium bins. The conservative default is a deliberate design choice.

**5. Simplicity prevents overfitting to edge cases.**
Three rules cover all 27 possible input combinations (3 × 3 × 3). The logic is simple enough to verify by inspection. Introducing a weighted scoring scheme or logistic regression fusion would add tunable parameters that could be incorrectly calibrated on a small validation set.

**6. Literature gap confirms no existing system fuses multiple criteria — this work fills that gap.**
Every paper in the literature review solves a *single* perception problem: Liu et al. (2024) predict mass only; Liu et al. (2025) detect disease only; Golzar et al. (2024) classify shape only; Nuraini et al. (2023) classify colour ripeness only; Clement et al. (2013) measure curvature only; Mia et al. (2021) recognise disease only. Not one produces a multi-criteria A/B/C quality grade aligned with a food standard. The rule-based fusion layer is the novel contribution that transforms individual perception results into a standards-compliant grade — the very gap the literature identifies.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Rule-based systems are brittle. A learning-based fusion (e.g., logistic regression, random forest) would be more flexible and accurate."

**Who asks this:** Dr. Woo Chaw Seng (ML background).

> *"Rule-based systems don't generalise. A trained fusion model could learn the optimal weight for each criterion and outperform your hard-coded rules. Why didn't you train a fusion classifier?"*

**Defense:**

A trained fusion classifier would require a labelled dataset of cucumbers with ground-truth grades from human graders, plus the three criteria measurements. Two problems:

First, I do not yet have this dataset — collecting it is a FYP 2 task (empirical validation). Building a fusion classifier before I have empirical calibration of the thresholds would be training on theoretically-derived inputs, producing a classifier that encodes theoretical mistakes as learned weights.

Second, and more fundamentally: the grading criteria are **legally defined** by an international food standard, not learned from data. A logistic regression might learn that a slightly crooked cucumber with no defects and perfect colour can be Grade A — but the standard explicitly says otherwise. The rule-based system guarantees standard compliance; a learned classifier might violate it in unpredictable ways.

When I have empirical threshold calibration data in FYP 2, a data-driven fusion layer becomes much more defensible. For now, rules are correct.

Golzar et al. (2024) illustrate precisely the limitation of pure ML classification for grading: their CNN-GAP achieved 94.14% accuracy classifying cucumbers into "sound / curved / defective" — three broad labels. But a label of "curved" does not tell a buyer *how curved*, does not assign a standards-compliant grade, and cannot be combined with colour and defect data to produce an A/B/C decision. Their result is impressive as a classification problem; it is useless as a grading system. Classification accuracy on a single criterion ≠ grading capability across multiple criteria. Rule-based fusion is not a failure of ambition — it is the only approach that integrates multiple criteria while remaining standard-compliant.

---

### Attack 2 — "Your veto rule is too aggressive. A slightly crooked cucumber with perfect colour and no defects gets Grade B. Shouldn't it be Grade A with a minor deduction?"

**Who asks this:** Either panelist — practical grading logic.

> *"The veto logic seems harsh. A cucumber that is slightly crooked but otherwise perfect is not as bad as one with rot. Your binary veto treats them identically in terms of Grade B assignment."*

**Defense:**

The veto does not treat them identically — it assigns them both Grade B, not Grade C. The *severity* difference is captured in the grade separation: Grade C is the reject bin, Grade B is the standard/acceptable bin, Grade A is the premium bin.

Within Grade B, the system does record which criteria triggered the downgrade (the `grade_detail` field in the output). This allows downstream sorting to sub-sort within Grade B if required (e.g., "slightly crooked, otherwise perfect" cucumbers could be sold at a discount vs "minor defects" cucumbers).

More importantly, this is how the international standard works: Class I requires all criteria to be in tolerance. A cucumber failing any Class I criterion is Class II regardless of how good the other criteria are. I am implementing the standard faithfully — any deviation from veto logic would be a departure from the standard's intent.

---

### Attack 3 — "What if two criteria are borderline? A 14.9% curvature ratio (just below CROOKED) and a 19.9% yellow percentage (just below Grade C). These are functionally identical to Grade C cucumbers."

**Who asks this:** Dr. Woo Chaw Seng — threshold sensitivity analysis.

> *"Threshold-based classifiers have hard boundaries. A cucumber at 14.9% curvature ratio and 19.9% yellow is Grade B under your rules, but it is functionally identical to a Grade C cucumber. How do you handle this uncertainty?"*

**Defense:**

This is a well-known property of threshold-based classifiers — the decision boundary creates a cliff edge. The standard itself has this property; it specifies hard numerical tolerances, not probabilistic distributions.

Two mitigations are planned:

1. **Confidence reporting:** The pipeline already reports the raw metric values (curvature_ratio, yellow_pct) alongside the grade. A downstream user can apply their own tolerance band — for example, flagging cucumbers within 10% of any threshold boundary for manual inspection.

2. **Fuzzy zone introduction (FYP 2):** For cucumbers in the boundary zone (e.g., curvature_ratio within 15±2% or yellow_pct within 20±3%), a "borderline" flag can trigger an additional inspection step rather than an automatic grade assignment.

The standard itself does not specify uncertainty handling — it assumes measurements are precise. My FYP 1 implementation is faithful to this assumption. FYP 2 adds uncertainty quantification as an enhancement.

---

### Attack 4 — "Why do you default to Grade C when a module fails? Shouldn't you default to Grade B and flag for manual inspection?"

**Who asks this:** Dr. Narsimlu Kemsaram (systems reliability perspective).

> *"In production, module failures happen. Defaulting to Grade C means a perfectly good cucumber gets rejected just because of a software error. This is economically wasteful. Shouldn't Grade B + manual flag be the safer default?"*

**Defense:**

The choice between Grade C (reject) and Grade B + manual flag depends on the **error type** and **downstream consequence**.

In a food safety context, the asymmetric cost is: **false acceptance** (passing a bad cucumber as Grade A/B) is more harmful than **false rejection** (binning a good cucumber as Grade C). A module failure typically means "I cannot verify this cucumber's safety" — not "I verified it is safe but the software crashed." Defaulting to Grade C when safety cannot be verified is the food-safety-correct conservative choice.

However, you raise a valid point about economic waste. The FYP 2 plan includes distinguishing between two failure modes:
1. **Hard failure** (exception, missing data): Grade C + alert (conservative, as today).
2. **Low confidence** (model inference confidence < 0.5): Grade B + "requires manual inspection" flag.

This two-tier failure handling will reduce unnecessary Grade C assignments in ambiguous-but-not-clearly-failed cases, while still being conservative for hard failures. It is a FYP 2 engineering improvement documented in the next steps.
