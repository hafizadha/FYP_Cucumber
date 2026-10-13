# Module 2 — ROS Grading & Sorting System: Build Plan

Agent reference / working checklist. 7-week plan, 3–4 working days per week.

> **Scope:** Bridge the Module 1 CV grade → robotic arm sort, end to end.
> **Approach:** Build incrementally (one node at a time), **camera + CV first**,
> and drive the arm via **MoveIt IK from computed 3D poses** — no hardcoded joint angles
> for pick/grasp. A **state machine** (owned by `sort_controller`) gates the flow,
> with a **temporal-settle stability filter** before any ROI crop.

---

## System flow (state machine)

```
            ┌────────────────────────────────┐
            │  SCANNING (arm at scan pose)    │◄─────────────────┐
            │  camera scanning for cucumber   │                  │
            └───────────────┬────────────────┘                  │
                            │ detect (limit to ONE cucumber)     │ sort complete
                            ▼                                    │
                    ┌───────────────┐   stable?   ┌─────────────┐ │
                    │  STABILIZING  │────────────►│  CROP (ROI) │ │
                    │  (settle gate)│             │  freeze ROI │ │
                    └───────────────┘             └──────┬──────┘ │
                                                         │ ROI    │
                                                         ▼        │
                                                  ┌─────────────┐ │
                                                  │  ANALYZING  │ │ curvature + colour + defects
                                                  └──────┬──────┘ │
                                                         │ grade   │
                                                         ▼        │
                                                   ┌──────────┐   │
                                                   │  GRADED  │   │
                                                   └─────┬────┘   │
                                                         │ set "SORTING" state
                                                         ▼        │
                                              ┌────────────────┐  │
                                              │ compute grasp  │  │
                                              │ pose (calc)    │  │
                                              └───────┬────────┘  │
                                                      ▼           │
                                               ┌────────────┐     │
                                               │  SORTING   │─────┘
                                               │ arm IK → bin│
                                               └────────────┘
```

## Node responsibilities

```
camera driver (orbbec_camera gemini.launch.xml / usb_cam fallback)
        │ /camera/color + /camera/depth + camera_info
        ▼
┌─ cucumber_perception ──────────────────────────────────────────┐
│  DETECT   : YOLOv11-seg → keep ONE instance (highest conf)      │
│  STABILIZE: temporal settle gate (see below)                    │
│  CROP     : freeze ROI on settle                                │
│  ANALYZE  : curvature + colour + defects (reuse Module 1)       │
│  GRADE    : assign_grade()                                      │
│  GRASP    : depth → camera_optical → base_link (TF) → pick_xyz  │
│  publish  : /cucumber/grade_result {grade, pick_xyz, angle}     │
└──────────────────────────────┬─────────────────────────────────┘
                               │ GradeResult
                               ▼
┌─ sort_controller (owns the loop FSM) ───────────────────────────┐
│  INIT     → move arm to the SCANNING pose (same as arm_home)    │
│  SCANNING → enable perception; wait for GradeResult             │
│  SORTING  → disable perception (latch) → MoveIt IK pose goals:  │
│             pre-grasp → grasp → lift → above_bin(grade) → drop  │
│  → back to SCANNING pose → SCANNING (next cucumber)             │
└──────────────────────────────────────────────────────────────────┘
```

## Stability gate (temporal settle)

Perception tracks the single detection frame-to-frame. Crop **only** when, for
**N consecutive frames** (default 5 @ ~10 fps ≈ 0.5 s), the centroid displacement
**and** mask-area change are both below ε. Any detection loss or centroid jump
resets the counter. This prevents bad masks from partial / entering cucumbers.

- `N` (still frames), `ε_centroid` (px), `ε_area` (frac), and settle timeout are
  configurable in a YAML file so they can be tuned live.

## Key details / constraints

- **Single cucumber per cycle** — if YOLO detects >1 instance, keep the
  highest-confidence one and ignore the rest this cycle.
- **No hardcoded joints for pick/grasp** — perception computes `pick_xyz` +
  `pick_angle_rad`; the arm controller only runs IK.
- **Scan latch** — `sort_controller` disables perception during SORTING so the
  arm's own motion / the same cucumber isn't re-detected immediately.
- **Grading pose** = arm pose that points the on-arm camera at the tray. Joints
  to be supplied by the user; expose as a config value in `sort_controller`.

---

## Guiding principles

1. One node at a time; verify each before the next.
2. Camera/CV first — establish real perception before touching the arm.
3. **No hardcoded joints for pick/grasp.** The camera publishes the cucumber's 3D pose;
   the arm controller converts pose → joints through MoveIt IK.
4. Reuse Module 1 code as an imported library (do not copy):
   `Module_1/scripts/inference.py`, `grading.py`, `color_analysis.py`,
   `curvature_analysis.py`, `defect_analysis.py`.

## Key facts & teaching references

- Arm simulation lives in `Module_2/agrobot_sim_ws/`.
- How joints are currently moved (hardcoded — to be replaced by IK):
  - `src/agrobot_scene/agrobot_scene/pick_place.py` — `move_to()` uses `JointConstraint`
    against `ARM_POSES`; `gripper()` drives the 2-joint gripper via JTC.
  - `src/agrobot_moveit_config/config/agrobot.srdf` — named `<group_state>` poses.
  - `src/agrobot_scene/agrobot_scene/scene_setup.py` — table + 3 bins, **known Cartesian positions**.
  - `src/agrobot_moveit_config/config/kinematics.yaml` — KDL IK solver.
- There is **no camera driver** in the repo yet — `camera_link` is only a visual mesh
  (`camera_joint` fixed at `xyz=(0.02, 0, 0.10926)` on `link_5`).
- Target architecture spec: `docs/Viva_Defense/ROS2_Node_Architecture.md`.
- Grade fusion rules: `Module_1/scripts/grading.py` (`assign_grade()`).
- Thresholds: `Module_1/config.yaml`.
- **How to run:** `Module_2/README.md` (real joints in §3b) · arm-only
  `agrobot_sim_ws/RUN_GUIDE.md` (§4) · weekly logs `WEEK_1_LOG.md`, `WEEK_2_LOG.md`.
- **Real joints:** `agrobot_scene robot_hw` mirrors `/joint_states` onto the bus
  servos via `ros_robot_controller`; enable with `run_module1.sh hardware:=true`.
- **Depth node:** `cucumber_depth_node` publishes camera-frame `Depth3DResult` on
  `/cucumber/depth_result`; needs `depth_registration:=true` (camera default).
- **No accuracy drift on the Orin:** `analyze_mask()` / `grade_cucumber()` /
  `analyze_defects()` scoring is untouched; only serialization, scheduling and
  visualization changed (`WEEK_2_LOG.md` §6e).

## TF / frames

```
world ──(virtual fixed)── base_link
base_link → link_1…link_5 → camera_link (camera_joint, fixed)
camera_link → astra_color_optical → astra_depth_optical   (driver-published TF)
```

Pick-pose path: **pixel + depth → camera_optical 3D → base_link 3D (TF lookup) → IK joints**.

---

## Week 1 (3 days) — Camera bring-up + first CV node

- [x] Install/verify camera driver. **Device is an Orbbec Gemini / Gemini Max**
      (`2bc5:0614` depth + `2bc5:0511` RGB) → use `gemini.launch.xml`, **not**
      `astra.launch.xml` (the Astra launch requests 640x480 depth/IR modes this
      device rejects).
- [x] Confirm topics: `/camera/color/image_raw`, `/camera/depth/image_raw`,
      `/camera/color/camera_info`, `/camera/depth/camera_info`.
- [x] Confirm **factory intrinsics valid — no checkerboard/calibration needed**
      (validated at 640x480): colour `fx=fy=453.85, cx=327.15, cy=239.83`,
      `D=[0.0497,-0.073,0,0,0]`; depth same `K`, `D=0`. Colour stream is
      **`rgb8`** (RGB order, not BGR).
- [x] Confirm TF `camera_link → …_optical`. Driver publishes on **`/tf`**
      (dynamic while `tf_publish_rate>0`), **not `/tf_static`**.
- [x] Create new `ros2_ws`; scaffold `cucumber_msgs` (CucumberDetection, GradeResult, CurvatureResult, ColourResult, DefectResult, Depth3DResult).
- [x] Colcon build passes.
- [x] `cucumber_perception` node v1: subscribe `Image`, run YOLOv11-seg, **keep single highest-confidence instance**, publish detection + annotated `vis_frame`.
- [x] Harden `scripts/verify_camera.sh`: topics, rates, encodings, dimensions,
      `camera_info` (NaN check), and TF on **both** `/tf` and `/tf_static`
      (auto-detects the root frame).

**Calibration decision (Week 1):** factory intrinsics trusted; geometric
calibration deferred. Colour-specific calibration (grey/white reference card)
folded into the FYP 2 empirical threshold work, not here. Known driver quirks
documented in `Module_2/ros2_ws/README.md` §6.

**Done:** live single-instance detections visible in RViz / `rqt_image_view`.

---

## Week 2 (3–4 days) — Stability gate + analysis + grade

- [x] Stability gate: track single detection across frames; crop only after N still frames (centroid + area below ε).
- [x] Detection loss / jump resets the settle counter.
- [x] Freeze ROI on settle; run curvature + colour + defects (reuse Module 1).
- [x] `assign_grade()` → publish `GradeResult {grade, confidence, flags}` (grasp pose placeholder for now).
- [x] Make settle params (`N`, ε, timeout) configurable in YAML.

**Also delivered (arm, Week 2):** launch homes the arm to `scanning`
(`0, 62, -69, -65, 0`°) with the gripper at `partial_open`, and returns to `rest`
on shutdown; real-joint bringup added (`agrobot_scene robot_hw` +
`cucumber_bringup hardware.launch.py`, `hardware:=true`). Details: `WEEK_2_LOG.md`.

**Done:** stable ROI → correct grade published (`ros2 topic echo`); no crop on first detection.

---

## Week 3 (3–4 days) — Grasp computation + IK interface + sort_controller

> **Detailed plan:** `Module_2/WEEK_3_PLAN.md` (work packages WP1–WP7, contracts,
> verification). This section is the master checklist.

- [x] Grasp computation in perception: mask centroid + median-pooled depth → camera_optical 3D → `base_link` via TF; tilt from spine orientation.
      `cucumber_depth_node` now TF-transforms the point into `base_link` and the
      analysis node attaches it to `GradeResult.pick_xyz`/`pick_angle_rad`.
      Details: `WEEK_3_LOG.md` §2.
- [x] Publish `GradeResult {grade, pick_xyz, pick_angle_rad}` — real values;
      `no_grasp` flag when no fresh depth. Details: `WEEK_3_LOG.md` §3.
- [x] `moveit_interface.py` with `plan_to_pose(PoseStamped)` using a **pose constraint** (not `JointConstraint`).
- [~] Verify MoveIt solves IK and the arm reaches an arbitrary xyz —
      `moveit_smoke` entry point added; needs a live MoveIt run to confirm.
- [x] `sort_controller` FSM node: INIT (move arm to `scanning`) → SCANNING (enable perception) → SORTING (disable perception, execute pick/place) → back to SCANNING.
- [x] Grasp sequence as Cartesian poses: `pre-grasp (pick_xyz + approach height)` → `grasp` → `lift` → `above_bin(grade)` → `release`.
- [x] Gripper open/close via JTC (unchanged — 2-joint gripper; grasp closure tunable).
- [x] Grade→bin pose mapping from `scene_setup.py` bin coordinates.
- [x] Safety: no (valid) `GradeResult` = no motion (`actionable_grade` gate).

**Also delivered (pre-Week-3):** grade-analysis inspection images
(`save_output_images`, `WEEK_2_LOG.md` §6c) and a large Jetson-Orin performance
pass with no accuracy change — slimmed `CucumberDetection` (no full-res mask),
lazy defect model, lean defaults, and a corrected stale-process kill list
(`WEEK_2_LOG.md` §6e).

**Done:** real camera → arm holds `scanning`, then IK-sorts to correct bin in RViz (no Gazebo).

---

## Week 4 (3–4 days) — End-to-end in RViz + launch files (Gazebo dropped)

> **Decision: Gazebo physics is not used.** The arm runs MoveIt on mock hardware
> and the real servos are driven by the `robot_hw` bridge, so Gazebo dynamics do
> not transfer to hardware; the Gazebo world has no camera or cucumber, so the
> vision→sort loop cannot run there. RViz mock-MoveIt already proves IK +
> reachability, and MoveIt's planning scene handles collision. The freed time
> goes to hand-eye calibration (the highest-accuracy-risk item).

- [ ] `full_system.launch.py` + `module1_only.launch.py`.
- [ ] Camera driver + perception + `sort_controller` all up together.
- [ ] Wire the real camera feed through.
- [ ] Full loop in RViz (mock): place cucumber → stabilize → grade → IK pick → correct bin → return grading.
- [ ] Multi-cycle (sort → return grading → next cucumber), scan-enable latch verified.
- [ ] rosbag a run for offline replay.
- [ ] Start hand-eye calibration (target selection + first captures; finish in Week 5).

**Done:** correct bin placement driven entirely by computed pose; zero hardcoded arm joints.

---

## Week 5 (3–4 days) — Hand-eye calibration (finish) + physical arm

- [ ] Finish hand-eye calibration (checkerboard, multiple arm poses). Alternative if no
      checkerboard: a ChArUco/circle-grid target, an ArUco tracker
      (`easy_handeye2`), or point-pair registration using depth-derived 3D
      points vs robot base points (RGB-D shortcut).
- [ ] Refine `camera_link → optical` / `base → camera` transform; publish as static TF.
- [x] Bridge to physical robot driver — `agrobot_scene robot_hw` (serial via
      `ros_robot_controller`); delivered early in Week 2 (`WEEK_2_LOG.md`).
- [ ] Set grading-pose joints (user-provided) in `sort_controller` config.
- [ ] First physical pick/place on real servos (start from RViz-verified poses).
- [ ] Validate: detected pixel → real end-effector position; pick error < 5 mm.
- [ ] Tune grasp depth / gripper gap for real cucumbers.

---

## Week 6 (3–4 days) — NFR measurement & hardening

- [ ] Measure end-to-end cycle time (≤ 15 s, NFR4).
- [ ] Measure bin placement accuracy.
- [ ] Fix IK failures, collision rejection, depth-noise cases.
- [ ] Failure-mode hardening: no detection → no motion; `low_confidence` flag handling.

---

## Week 7 (3 days) — Buffer + documentation

- [ ] Buffer for debugging / tuning.
- [ ] Dashboard handoff via `/cucumber/grade_result` + `vis_frame`.
- [ ] Demo / viva prep.
- [ ] Record results (cycle time, bin accuracy, pick error).

---

## Dependencies & risks

| Risk | Mitigation |
|---|---|
| Camera driver flaky / no Astra driver | Fallback to `usb_cam` (colour only) + fixed tray Z for pick height in sim; keep depth for hardware. |
| KDL IK fails on some grasp poses | Add orientation tolerance / seeded start pose; fall back to TRAC-IK. |
| Depth noise on waxy cucumber surface | Median-pool depth over centroid region; fixed-height tray as backup. |
| Grasp orientation ambiguity | Use `tilt_angle_rad` only for yaw; keep gripper vertical. |
| Hand-eye error > 5 mm | Calibrate early (start W4, finish W5); iterate; log residual error. |
| Stability gate never settles (noise) | Loosen ε / raise N tolerance; add settle timeout → fall back to latest stable frame. |

## Definition of done (end of W6)

- Real camera → stable ROI → CV grade → IK pose → arm places cucumber in the **correct** bin.
- **No hardcoded joint angles** for pick/grasp; flow follows the state machine.
- Cycle time measured ≤ 15 s; bin accuracy recorded.
