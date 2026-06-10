# Waterfall Methodology — Sequential Phase-Gate Development

---

## How It Works

The project follows the **Waterfall development model**: a sequential, phase-gated process where each phase must be completed and validated before the next begins.

### Phase Structure

```
Phase 1 — Requirements & Design
    │  Outputs: SRS, system architecture, technology selection
    │  Gate: Supervisor sign-off on scope and NFRs
    ▼
Phase 2 — Data Collection & Annotation
    │  Outputs: ~1,400 cucumber images, annotated polygon masks, ~280 defect images
    │  Gate: Annotation quality review complete
    ▼
Phase 3 — Model Training & Validation
    │  Outputs: YOLOv11-seg weights, mAP@50 = 0.953 (NFR 2 achieved)
    │  Gate: mAP@50 ≥ 85% on held-out test split
    ▼
Phase 4 — Analysis Module Implementation
    │  Outputs: curvature_node, colour_node, defect_node (stub), grade_fusion_node
    │  Gate: Per-module unit tests pass on synthetic inputs
    ▼
Phase 5 — ROS 2 Integration & Simulation
    │  Outputs: Full pipeline in Gazebo, end-to-end grading from camera feed
    │  Gate: Integration tests pass; mock cucumber dataset graded correctly
    ▼
Phase 6 — Evaluation & FYP 1 Submission
    │  Outputs: Report, slides, mAP results, demo video
    └  Gate: All NFRs assessed; FYP 1 report submitted
```

### Why Each Phase Depends Strictly on the Previous

| Dependency | Why it is hard |
|---|---|
| Training cannot begin before annotation | The model has no target labels without polygon masks |
| Analysis modules cannot be built before validated masks | Curvature skeleton requires a clean binary mask; a poorly segmented mask produces a broken centreline |
| ROS 2 integration cannot begin before working modules | The pipeline subscriber/publisher graph has no publishers without functioning perception nodes |
| Evaluation cannot begin before integration | NFR 1 (grading accuracy) requires the full end-to-end pipeline to produce grades |

No sprint or iteration can cross these boundaries — each gate is a true prerequisite, not an arbitrary milestone.

---

## Justification for Waterfall

**1. Requirements are fully specified before development begins.**
UN/ECE FFV-26 defines all grading criteria, tolerances, and measurement units in advance. There is no stakeholder who will change the colour criterion or the curvature tolerance during development. The risk in this project is *execution within fixed requirements*, not *discovering requirements as work progresses*. Agile's value is in the second case; Waterfall's value is in the first.

**2. The dependency chain is strictly linear.**
A model that cannot segment cucumbers makes every downstream module undefined. There is no useful iteration between "write the colour module" and "improve the segmentation model" — the colour module's output is meaningless until the segmentation model's masks are valid. In Agile, you only iterate when work from different phases can influence each other. Here, the phases do not interact — they pipeline.

**3. Phase gates enforce quality before work multiplies.**
A defect in the annotation phase (e.g., mislabelled polygon masks) that is not caught at the Phase 2 gate propagates into training, producing a model that learns the wrong thing. Fixing it after Phase 3 requires re-annotation and full retraining. The gate catches it when the fix cost is lowest — a property Waterfall formalises that Agile's continuous delivery model does not.

**4. Academic deliverable structure maps to phases, not sprints.**
FYP 1 deliverable = Phases 1–6. FYP 2 deliverable = refinement of Phase 3 (defect model training), Phase 4 (calibration), Phase 5 (physical robot integration), Phase 6 (full evaluation). The two-semester academic structure is itself a waterfall gate — FYP 1 must be complete before FYP 2 begins. Adopting an Agile model within the phase would not change this external gate structure.

**5. Safety-critical food system requires documented, traceable decisions.**
Every design decision in the pipeline must be traceable to a requirement in the SRS or the food standard. Waterfall's document-first, gate-reviewed structure produces this traceability naturally. Agile's "working software over documentation" principle is counterproductive when the output must be certified against an international standard.

---

## FYP 1 vs FYP 2 Waterfall Scope

| Phase | FYP 1 | FYP 2 |
|---|---|---|
| Requirements | Complete (SRS, NFRs) | Refinements only (threshold calibration targets) |
| Data Collection | ~1,400 cucumber + ~280 defect images | +Data augmentation, +calibration set |
| Model Training | YOLOv11-seg mAP=0.953 | YOLOv11-obb defect model (NFR 3) |
| Analysis Modules | Curvature + Colour complete; Defect = stub | Defect module trained and live |
| Integration | Gazebo simulation | Physical robot, hand-eye calibration |
| Evaluation | NFR 2 achieved; NFR 1, 3, 4 deferred | Full NFR 1–4 measurement |

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Why Waterfall? Agile would let you adapt when things don't go as planned."

**Who asks this:** Either panelist.

> *"Software development is inherently uncertain. Agile lets you respond to change. What happens if Phase 3 doesn't achieve the target mAP? Your whole plan breaks."*

**Defense:**

Agile adds value when requirements are uncertain or when phases interact through feedback loops. Neither applies here:

- **Requirements are certain:** UN/ECE FFV-26 defines grading criteria in a published standard. No stakeholder will move the threshold from 10% to 12% midway through development. There is no "product owner" who can update the colour criterion in Sprint 3.

- **Phases do not produce feedback into earlier phases:** If the segmentation model achieves mAP = 0.80 instead of 0.85, the response is not "go back and change the requirements" — it is "collect more data and retrain." That is a Phase 3 retry within the Waterfall gate, not an Agile sprint.

**What happens if mAP falls below 85%?** The Phase 3 gate does not pass. Phase 4 does not begin. This is not a plan failure — it is Waterfall working correctly. The phase gate exists specifically to prevent building downstream modules on a failing model. The equivalent Agile response would be a sprint retrospective, but the fix (more data + retraining) takes weeks — longer than any sprint. The gate gives the same signal at the right time.

**The honest answer:** Agile would make this project *easier to manage socially* (regular progress visibility, sprint velocity) but not *technically superior*. The dependency structure is strict and real — no amount of sprint planning changes the fact that the analysis modules need valid masks.

---

### Attack 2 — "Waterfall is outdated. Industry uses Agile/Scrum. You're applying a 1970s methodology."

**Who asks this:** Dr. Woo Chaw Seng.

> *"No serious software project uses Waterfall anymore. Why did you choose an archaic methodology?"*

**Defense:**

This is a common misconception: Waterfall is not archaic — it is context-appropriate. The domains where Waterfall is still correct are also the domains where correctness matters most: embedded systems, safety-critical systems, medical devices, aerospace. The IEEE Std 12207 (Systems and Software Lifecycle Processes) formally defines sequential lifecycle models as appropriate when "requirements are well understood and stable at the beginning of the project."

More importantly: **this project is a data pipeline, not a product.** Agile was designed for iterative product development where user feedback shapes requirements. This project has no users providing feedback during development — the food standard is the only requirement source, and it does not hold sprint reviews. Industry pipelines for training ML models (MLOps) use exactly this sequential structure: define → collect → annotate → train → evaluate → deploy.

The methodology choice is not a philosophical preference — it reflects the actual structure of the work.

---

### Attack 3 — "What if you discover in Phase 4 that your Phase 2 annotation is wrong? Do you have to redo everything?"

**Who asks this:** Dr. Woo Chaw Seng.

> *"In practice, downstream phases often reveal problems in upstream work. If a curvature analysis produces garbage because the masks are wrong, you're forced to restart Phase 2 with no mechanism for backtracking built into your methodology."*

**Defense:**

Waterfall does permit backtracking — it is the *unplanned* backtracking that Waterfall discourages, not correction. Each phase gate is specifically designed to catch upstream problems *before* they propagate downstream.

In practice, the Phase 2 gate (annotation quality review) caught inconsistencies before training began. The review pass — annotating a random 20% sample a second time after a 1–2 week gap — is the quality control mechanism built into Phase 2. Phase 3's validation metric (mAP@50) is the second catch: a model that consistently underpredicts in one region is evidence of annotation bias, not just small data.

If the Phase 4 curvature module produced garbage, the investigation would identify whether the root cause is:
- A mask quality issue → reopen Phase 2 annotation gate (planned backtrack)
- A skeletonization parameter issue → fix within Phase 4 (intra-phase iteration)
- A fundamental algorithmic issue → Phase 4 design change

Waterfall does not prohibit backtracking when new information is discovered. It requires that the decision to backtrack be explicit and documented — not ad hoc. This is the correct engineering response to a discovered fault.

---

### Attack 4 — "You have two FYP semesters. Why not run Agile sprints across both?"

**Who asks this:** Either panelist.

> *"Two semesters is plenty of time for 4–6 sprints. Sprints would give you regular deliverables, visible progress, and the ability to adapt. Why lock into a phase structure?"*

**Defense:**

The two-semester structure is *itself* the phase gate structure:

- **FYP 1 gate:** Submit report and pass viva. This enforces that requirements, architecture, and the core perception pipeline are validated before FYP 2 begins.
- **FYP 2 gate:** Physical demonstration with trained defect model and evaluated NFRs.

Running Agile within FYP 1 would not change these external gates. And within FYP 1, the deliverables are:
- A trained segmentation model (Phase 3)
- A working grading pipeline (Phases 4–5)
- A validated NFR 2 result (Phase 6)

These deliverables are sequential by nature. A Sprint 2 delivery of "partially annotated dataset + skeleton of curvature module" would produce no runnable artifact — the model is not trained yet. Sprint demos require something to demonstrate; the pipeline has nothing to show until Phase 3 is complete.

---

### Attack 5 — "Your Waterfall plan assumes FYP 2 continues exactly where FYP 1 ended. What if there's a semester gap or a change in project scope?"

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"FYP 2 picks up after a holiday break. Knowledge transfer gaps, supervisor changes, or scope updates could invalidate your phase assumptions."*

**Defense:**

This is a project management risk, not a methodology flaw. The mitigation is documentation — specifically, this viva defense document and the `FYP2_Next_Steps.md` file, which captures:
- Exact technical debt items and their phase assignment
- Decision rationale for each design choice (so a resuming team understands *why*, not just *what*)
- Explicit FYP 2 calibration targets and evaluation protocols

Waterfall's document-first ethos is the correct mitigation for a handoff risk. An Agile sprint history ("user stories completed") would be far less useful for resuming work than the annotated technical record Waterfall produces.
