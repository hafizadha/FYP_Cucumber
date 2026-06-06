# NFR 4 — End-to-End Cycle Time ≤ 15 Seconds

---

## What This NFR Means

From the moment a cucumber is placed on the sorting tray and imaged, to the moment the robotic arm has deposited it into the correct grade bin, the total elapsed time must not exceed **15 seconds**.

This is a **system-level** NFR — it covers the full pipeline including vision, grading, motion planning, and robot execution.

---

## Why 15 Seconds Was Chosen

The 15-second target is derived from a **bottom-up time budget** across all pipeline stages:

| Stage | Component | Estimated Time | Notes |
|---|---|---|---|
| **Image capture** | Camera frame grab | ~0.1 s | USB camera, triggered capture |
| **Segmentation** | YOLOv11-seg inference | ~0.3–0.5 s | CPU inference on laptop; GPU would reduce to ~0.05 s |
| **Curvature analysis** | Skeletonize + RMS | ~0.1–0.2 s | scikit-image on CPU |
| **Colour analysis** | HSV pixel classification | ~0.05–0.1 s | NumPy vectorised |
| **Defect analysis** | YOLOv11-seg inference | ~0.3–0.5 s | Same model type as segmentation |
| **Grade fusion** | Rule evaluation | < 0.01 s | Pure Python logic |
| **ROS 2 overhead** | Node communication latency | ~0.5–2 s | Topic publish/subscribe roundtrip |
| **MoveIt motion planning** | 6-DOF arm trajectory planning | ~1–3 s | IK solve + collision check |
| **Robot arm execution** | Pick + place motion | ~5–10 s | Student-built 6-DOF at safe speeds |
| **TOTAL** | | **~8–16 s** | Upper bound: 15 s target |

**Why not tighter than 15 s?**
- The robot arm is a **student-built 6-DOF system running at safe, conservative speeds**. Commercial arms execute pick-and-place in 1–2 s; student arms with stepper motors and no force sensing operate at 5–10 s per motion.
- MoveIt trajectory planning on a laptop CPU takes 1–3 s depending on collision environment complexity.
- These are hardware constraints, not software optimisation problems.

**Why not looser than 15 s?**
- Below 15 s gives acceptable **practical throughput**: 4 cucumbers/minute = ~240/hour.
- Above 15 s (e.g., 30 s) would make the system commercially uninteresting — commercial lines handle 3–8 pieces/second.
- 15 s represents the ceiling for a **proof-of-concept student prototype** that demonstrates viability.

---

## Current Status

**Vision pipeline only — not yet integrated with the robot arm.**

Measured vision-only pipeline time (on a mid-range laptop, CPU only):
- Segmentation + analysis + grading: ~0.8–1.2 s per image.

The robotic arm integration and full end-to-end timing test are **FYP 2 milestones**.

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "15 seconds per cucumber is commercially unviable. Industrial sorters handle 3–5 pieces per second. Why is this acceptable?"

**Who asks this:** Dr. Narsimlu Kemsaram (industrial systems perspective).

> *"Real cucumber sorting machines process 3–5 cucumbers per second. At 15 seconds each, your system is 45–75× slower. This is not a viable product — it's a lab toy."*

**Defense:**

I agree that 15 s/cucumber is not commercial throughput. This system is explicitly scoped as a **laboratory proof-of-concept**, not a production sorter.

The purpose of this FYP is to demonstrate that the vision pipeline is accurate enough to make correct grading decisions — not to demonstrate that a student-built robot arm can operate at industrial speeds. The two questions are decoupled: throughput is a hardware and systems engineering problem; accuracy is the computer vision research question this FYP addresses.

The path from proof-of-concept to commercial throughput is well-understood:
1. **Replace student arm with industrial arm** (UR5/FANUC): reduces motion time from 5–10 s to 0.5–1 s.
2. **GPU inference**: reduces vision time from ~1 s to ~50 ms.
3. **Parallel processing**: while the arm is placing cucumber N, the camera images cucumber N+1.
4. **Conveyor integration**: eliminates the arm pick step entirely; deflector gates sort on a moving belt.

The 15 s NFR is appropriate for this system. Claiming commercial speeds would be dishonest without industrial hardware.

---

### Attack 2 — "You haven't measured the 15-second NFR either. Your timing estimates are speculative. How do you know the system will meet this target?"

**Who asks this:** Either panelist.

> *"You've measured your vision pipeline at ~1 second. But you have no robot arm integrated, no ROS 2 node latency measured, no MoveIt planning tested. Your timing budget could be completely wrong."*

**Defense:**

The vision pipeline timing (~0.8–1.2 s) is measured on actual hardware. The remaining components are estimated from:
1. **ROS 2 overhead:** 0.5–2 s is documented in ROS 2 performance benchmarks for topic-based communication on a single-board computer (Raspberry Pi 4, similar to a laptop i5).
2. **MoveIt planning time:** 1–3 s is from the MoveIt tutorials and academic papers on 6-DOF arm motion planning in cluttered environments.
3. **Robot motion time:** 5–10 s is estimated from the arm's maximum angular velocity at safe operating speeds for a student-built system.

The total (8–16 s) spans the 15 s target, meaning the NFR is **achievable but not guaranteed** — whether it lands below 15 s depends on actual MoveIt tuning and arm velocity settings.

The honest FYP 2 deliverable is: measured end-to-end timing with variance, and a tuning report identifying where time is spent. If the target is not met at safe arm speeds, the NFR can be revised with empirical justification.

---

### Attack 3 — "What if multiple cucumbers need to be graded simultaneously? Your cycle time assumes one cucumber at a time."

**Who asks this:** Dr. Narsimlu Kemsaram.

> *"In real use, a tray might have 5–10 cucumbers. Your pipeline would need to grade and sort all of them. The total time would be 75–150 seconds for a 5-cucumber tray. That's impractical."*

**Defense:**

The multi-cucumber scenario is addressed in two ways by the system architecture:

1. **Parallel vision, sequential pick:** The YOLOv11-seg model detects and grades **all cucumbers in the image simultaneously** in a single inference pass. All five cucumbers are graded in ~1 s (not 1 s × 5 = 5 s). The robotic arm then picks and places them sequentially — this is the bottleneck.

2. **Multiple-arm or conveyor architecture (FYP 2+):** A conveyor belt with divert gates (pneumatic deflectors triggered by the grade signal) eliminates the sequential arm pick step entirely. The vision system grades in real-time as cucumbers pass the camera, and deflectors route them to the correct bin at full belt speed.

For the FYP 2 single-arm scope, the 15 s NFR applies per cucumber in the queue. A 5-cucumber tray takes 5 × 15 s = 75 s. For a proof-of-concept demonstration, this is acceptable — the goal is to demonstrate correctness, not throughput.

---

### Attack 4 — "ROS 2 adds significant latency for what is a simple serial pipeline. Why use ROS 2 at all? You could hard-code the serial execution without messaging overhead."

**Who asks this:** Dr. Narsimlu Kemsaram (robotics middleware familiarity).

> *"ROS 2's publisher-subscriber model adds 0.5–2 s overhead. For a two-node system (vision + arm), you could eliminate this with a direct function call. The middleware is overkill."*

**Defense:**

This is a valid engineering trade-off. For a simple two-component pipeline, ROS 2's overhead is overhead without architectural benefit.

ROS 2 was chosen for three reasons:

1. **Extensibility:** The FYP 2+ vision includes adding a quality verification camera after the arm deposits the cucumber. Adding a third node to a ROS 2 system is a configuration change; adding it to a hard-coded serial pipeline requires refactoring.
2. **Standard robotics interface:** MoveIt 2 — the arm motion planning framework — has native ROS 2 integration. Bypassing ROS 2 means re-implementing the MoveIt interface from scratch.
3. **Observability:** ROS 2's topic logging (ROS Bag) provides automatic recording of all vision outputs and arm commands for debugging. This is highly valuable in a student project where post-hoc debugging is often the only option.

The 0.5–2 s ROS 2 overhead is explicitly included in the 15 s time budget. If the system is consistently over 15 s due to ROS 2 overhead, switching to direct-call for the vision-to-arm signal (while keeping ROS 2 for MoveIt) is a straightforward optimisation.
