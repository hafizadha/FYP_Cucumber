# Module 2 — ROS Grading & Sorting System: Build Plan

Agent reference / working checklist. 7-week plan, 3–4 working days per week.

> **Scope:** Bridge the Module 1 CV grade → robotic arm sort, end to end.
> **Approach:** Build incrementally (one node at a time), **camera + CV first**.
> MoveIt **IK** is used only to reach the **cucumber grasp** (from the computed 3D
> pose); every other arm move (`scanning`, `rest`, `sort_to_bin_<grade>`) is a
> **hardcoded joint pose**, so **no MoveIt planning scene** is needed. A **state
> machine** (owned by `sort_controller`) gates the flow, with a **temporal-settle
> stability filter** before any ROI crop.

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
                                               ┌─────────────────┐ │
                                               │  SORTING        │─┘
                                               │ grasp IK → bin  │
                                               └─────────────────┘
```

## Node responsibilities

```
camera driver (orbbec_camera gemini.launch.xml / usb_cam fallback)
        │ /camera/color + /camera/depth + camera_info
        ▼
┌─ cucumber_perception ──────────────────────────────────────────┐
│  DETECT   : YOLOv11-seg → keep ONE instance (highest conf)      │
│  STABILIZE: temporal settle gate (see below)                    │
│  CROP     : ROI = cleaned cucumber mask (not the bbox)          │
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
│  SORTING  → disable perception (latch) → grasp via MoveIt IK:   │
│             pre-grasp → grasp → lift → sort_to_bin (hardcoded)  │
│             → drop → back to SCANNING (next cucumber)           │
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
- **ROI = cleaned cucumber mask** — the seg node applies Module 1's `clean_mask`
  (largest connected component + hole fill) and crops tightly to the mask's
  extent, so analysis sees the cucumber with no background.
- **IK only while reaching the cucumber** — from the `scanning` pose the arm runs
  MoveIt IK for `pre-grasp` → `grasp` → `lift` (following the measured
  `pick_xyz`). Dropping uses the hardcoded `sort_to_bin_<grade>` joint pose, then
  the arm returns to `scanning` (hardcoded) — no planning scene, no Cartesian bin
  target.
- **Scan latch** — `sort_controller` disables perception during SORTING so the
  arm's own motion / the same cucumber isn't re-detected immediately.
- **Scan pose** = the hardcoded arm pose that points the camera at the tray
  (`scanning`: `0, 62, -69, -65, 0`°), used by both `arm_home` and `sort_controller`.

---

## Guiding principles

1. One node at a time; verify each before the next.
2. Camera/CV first — establish real perception before touching the arm.
3. **MoveIt IK only to reach the cucumber.** The camera publishes the cucumber's
   3D pose; the arm converts pose → joints through MoveIt IK for the grasp only.
   Every other move (`scanning`, `sort_to_bin_<grade>`, `rest`) is a hardcoded
   joint pose.
4. Reuse Module 1 code as an imported library (do not copy):
   `Module_1/scripts/inference.py`, `grading.py`, `color_analysis.py`,
   `curvature_analysis.py`, `defect_analysis.py`.

## Key facts & teaching references

- The physical arm stack lives in `cocoabot_ws` (read-only); the arm model is
  `cocoabot_description` and its MoveIt config is `cocoabot_moveit_config`.
- How joints are moved:
  - `cucumber_control/moveit_interface.py` — `plan_to_pose()` uses a
    `PositionConstraint` + `OrientationConstraint` for IK (cucumber grasp only);
    `arm_to()` uses hardcoded `ARM_POSES` (`scanning`, `rest`, `sort_to_bin_<grade>`).
  - `cocoabot_moveit_config/config/kinematics.yaml` — KDL IK solver.
- **How to run:** `Module_2/README.md` (real joints in §3b).
- **Real joints:** cocoabot's `robot_arm_controller` mirrors `/joint_states` onto
  the bus servos via `ros_robot_controller`; enable with `run_module1.sh hardware:=true`.
- **Depth node:** `cucumber_depth_node` publishes camera-frame `Depth3DResult` on
  `/cucumber/depth_result`; needs `depth_registration:=true` (camera default).
- **No accuracy drift on the Orin:** `analyze_mask()` / `grade_cucumber()` /
  `analyze_defects()` scoring is untouched; only serialization, scheduling and
  visualization changed.

## TF / frames

```
world ──(virtual fixed)── base_link
base_link → link_1…link_5 → camera_link (camera_joint, fixed)
camera_link → camera_color_optical_frame → camera_depth_optical_frame   (driver TF)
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
on shutdown; real-joint bringup added (cocoabot `robot_arm_controller` +
`cucumber_bringup hardware.launch.py`, `hardware:=true`).

**Done:** stable ROI → correct grade published (`ros2 topic echo`); no crop on first detection.

---

## Week 3 (3–4 days) — Grasp computation + IK interface + sort_controller

- [x] Grasp computation in perception: mask centroid + median-pooled depth → camera_optical 3D → `base_link` via TF; tilt from spine orientation.
      `cucumber_depth_node` now TF-transforms the point into `base_link` and the
      analysis node attaches it to `GradeResult.pick_xyz`/`pick_angle_rad`.
      Details: `WEEK_3_LOG.md` §2.
- [x] Publish `GradeResult {grade, pick_xyz, pick_angle_rad}` — real values;
      `no_grasp` flag when no fresh depth. Details: `WEEK_3_LOG.md` §3.
- [x] `moveit_interface.py` with `plan_to_pose(PoseStamped)` (pose constraint, IK)
      and `arm_to()` (hardcoded `ARM_POSES`).
- [x] `sort_controller` FSM node: INIT (move arm to `scanning`) → SCANNING (enable
      perception) → SORTING (disable perception, execute grasp + drop) → back to SCANNING.
- [x] Grasp via IK: `pre-grasp (pick_xyz + approach)` → `grasp` → `lift`; drop via
      hardcoded `sort_to_bin_<grade>` joint pose.
- [x] Gripper open/close via JTC (single `right_gripper_joint`; grasp closure tunable).
- [x] Safety: no (valid) `GradeResult` = no motion (`actionable_grade` gate).

**Also delivered (pre-Week-3):** grade-analysis inspection images
(`save_output_images`) and a large Jetson-Orin performance pass with no accuracy
change — slimmed `CucumberDetection` (no full-res mask), lazy defect model, lean
defaults, and a corrected stale-process kill list.

**Done:** real camera → arm holds `scanning`, then IK-grasps and drops to the
correct bin via hardcoded `sort_to_bin_<grade>` (no Gazebo).

---

## Week 4 (3–4 days) — End-to-end + launch files (Gazebo dropped)

> **Decision: Gazebo physics is not used.** The arm runs MoveIt on mock hardware
> and the real servos are driven by cocoabot's `robot_arm_controller` bridge, so
> Gazebo dynamics do not transfer to hardware; the Gazebo world has no camera or
> cucumber, so the vision→sort loop cannot run there. The freed time goes to
> hand-eye calibration (the highest-accuracy-risk item).

- [x] `module1_only.launch.py` — single entry for camera + perception + arm + sort.
- [x] Camera driver + perception + `sort_controller` all up together.
- [x] Full loop: place cucumber → stabilize → grade → IK grasp → drop to bin → return scanning.
- [ ] Multi-cycle (sort → return scanning → next cucumber), scan-enable latch verified.
- [ ] Start hand-eye calibration (target selection + first captures; finish in Week 5).

**Done:** correct bin placement via hardcoded `sort_to_bin_<grade>`; IK used only for the grasp.

---

## Week 5 (3–4 days) — Hand-eye calibration (finish) + physical arm

- [ ] Finish hand-eye calibration (checkerboard, multiple arm poses). Alternative if no
      checkerboard: a ChArUco/circle-grid target, an ArUco tracker
      (`easy_handeye2`), or point-pair registration using depth-derived 3D
      points vs robot base points (RGB-D shortcut).
- [ ] Refine `camera_link → optical` / `base → camera` transform; publish as static TF.
- [x] Bridge to physical robot driver — cocoabot `robot_arm_controller` (serial
      via `ros_robot_controller`).
- [ ] Verify the hardcoded `scanning` / `sort_to_bin_<grade>` joint poses on the
      physical arm; tune to the real tray + bins.
- [ ] First physical pick/place on real servos (start from the hardcoded poses).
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
| Camera driver flaky / no Orbbec driver | Fallback to `usb_cam` (colour only) + fixed tray Z for pick height; keep depth for hardware. |
| KDL IK fails on some grasp poses | Add orientation tolerance / seeded start pose; fall back to TRAC-IK. |
| Depth noise on waxy cucumber surface | Median-pool depth over centroid region; fixed-height tray as backup. |
| Grasp orientation ambiguity | Use `tilt_angle_rad` only for yaw; keep gripper vertical. |
| Hand-eye error > 5 mm | Calibrate early (start W4, finish W5); iterate; log residual error. |
| Stability gate never settles (noise) | Loosen ε / raise N tolerance; add settle timeout → fall back to latest stable frame. |

## Definition of done (end of W6)

- Real camera → stable ROI → CV grade → IK grasp → hardcoded `sort_to_bin` → arm
  places the cucumber in the **correct** bin, then returns to `scanning`.
- IK is used only to reach the cucumber; the scan/sort/rest moves are hardcoded
  joint poses. Flow follows the state machine.
- Cycle time measured ≤ 15 s; bin accuracy recorded.
