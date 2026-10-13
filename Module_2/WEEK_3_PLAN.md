# Module 2 — Week 3 Plan (detailed)

**Focus:** close the loop from CV grade → computed grasp pose → MoveIt IK → arm
sorts to the correct bin. No hardcoded joint angles for pick/grasp.
**Owner:** hafizadha · **Status:** planned (not started)
**Master checklist:** `PLAN.md` → "Week 3" · **Predecessor:** `WEEK_2_LOG.md`

---

## 1. Objective & definition of done

Complete the Week 3 block in `PLAN.md`:

- [ ] Finish depth back-projection: `camera_color_optical_frame → base_link` TF,
      so `pick_xyz` is arm-ready.
- [ ] Publish `GradeResult {grade, pick_xyz, pick_angle_rad}` (real values, not
      zero placeholders).
- [ ] `moveit_interface.py` with **`plan_to_pose(PoseStamped)`** (pose
      constraint, not `JointConstraint`).
- [ ] Verify MoveIt solves IK for an arbitrary reachable xyz.
- [ ] `sort_controller` FSM: `INIT → SCANNING → SORTING → SCANNING`.
- [ ] Grasp sequence as Cartesian poses: `pre_grasp → grasp → lift →
      above_bin(grade) → release → retreat`.
- [ ] Gripper open/close via JTC (unchanged 2-joint gripper).
- [ ] Grade→bin mapping from `scene_setup.py` bin coordinates.
- [ ] Safety: no (valid) `GradeResult` ⇒ no motion.

**Done =** real camera → stable ROI → CV grade → IK-sorted into the correct bin
in RViz (mock MoveIt), with zero hardcoded pick/grasp joints.

**Explicitly out of scope:** Gazebo physics (dropped — see `PLAN.md` Week 4
decision), hand-eye calibration (Week 5), physical servo actuation beyond the
existing `robot_hw` bridge.

---

## 2. Where we are (Week 1–2 recap, only what Week 3 touches)

| Piece | State | Where |
|---|---|---|
| Single-instance detection, slim `CucumberDetection` | done | `cucumber_seg_node.py`, `CucumberDetection.msg` |
| Stability gate → CROP → ANALYZE → GRADE | done | `cucumber_analysis_node.py`, `stability.py` |
| `GradeResult` published | done, `pick_xyz`/`pick_angle_rad` = 0 placeholders | `cucumber_analysis_node.py:515` |
| Depth back-projection (mask centroid + median depth) | done, **camera frame only** | `cucumber_depth_node.py` |
| `Depth3DResult` msg | documented as base frame, still published in camera frame | `Depth3DResult.msg:6` |
| Arm motion (named **joint** poses, no IK) | done | `pick_place.py:136` (`JointConstraint`) |
| Arm scene (table + 3 bins) | done, base_link coords | `scene_setup.py`, `pick_place.py:48` |
| Real-joint bridge | done (Week 2) | `robot_hw.py` |
| Arm start/stop homing | done | `arm_home.py` |
| MoveIt IK solver | KDL (`kinematics.yaml`) | risk item |

**Key gap:** nothing converts a camera-frame point into `base_link`, and nothing
plans to a *Cartesian* pose — the current arm code only replays named joint
configs.

---

## 3. Contracts (topics · frames · params)

### Frames / TF
```
world ─(fixed)→ base_link ─→ link_1…link_5 ─→ camera_link   (URDF, fixed mount)
camera_link ─→ camera_color_optical_frame                   (orbbec driver /tf)
```
`camera_color_optical_frame → base_link` therefore resolves at runtime through
the URDF mount — no extra static transform needed in sim (Week 5 does the real
hand-eye). **Verify** with `ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame`
while the camera driver is up.

### Topics
| Topic | Type | Change |
|---|---|---|
| `/cucumber/depth_result` | `Depth3DResult` | `header.frame_id = base_link`; `centroid_xyz` in base frame |
| `/cucumber/grade_result` | `GradeResult` | populate `pick_xyz` + `pick_angle_rad` |
| `/cucumber/scan_enable` | `std_msgs/Bool` | **new** — sort_controller gates perception (default true) |

### Message / flag additions
- No message *field* changes needed (`GradeResult` already has `pick_xyz`,
  `pick_angle_rad`).
- New pass-through flag string `no_grasp` on `GradeResult.flags` when no fresh
  depth result was available (sort_controller treats it as "do not move").

### New params (defaults)
`cucumber_depth_node`: `target_frame=base_link`, `tf_timeout_s=0.1`,
`fallback_to_camera_frame=true`.
`cucumber_analysis_node`: `depth_result_topic=/cucumber/depth_result`,
`grasp_max_age_s=0.5`.
`cucumber_seg_node`: `scan_enable_topic=/cucumber/scan_enable`.
`sort_controller`: see §5 WP5.

---

## 4. Decision needed — where `sort_controller` + `moveit_interface` live

`sort_controller` needs **both** `cucumber_msgs` (currently only in `ros2_ws`)
and MoveIt/control msgs (available in any ws). Two clean options:

**Option A (recommended) — new package `cucumber_control` in `ros2_ws/src/`.**
- Pros: `cucumber_msgs` lives in the same workspace; no cross-workspace build
  dependency; MoveIt/control msgs are standard.
- Cons: `moveit_interface.py` starts in a second workspace, so
  `agrobot_scene/{pick_place,reset,arm_home}.py` keep their own MoveIt code
  (they are arm-only demos; not broken).
- The plan's "refactor `pick_place.py` into `moveit_interface.py`" is honoured by
  **extracting** `pick_place.py`'s motion/scene logic into
  `cucumber_control/moveit_interface.py` (generalised with `plan_to_pose`);
  `pick_place.py` stays as the documented arm-only CLI.

**Option B — `moveit_interface.py` + `sort_controller` in `agrobot_scene`.**
- Pros: all arm logic in one package; `moveit_interface` reused by
  `pick_place`/`reset`/`arm_home`.
- Cons: `agrobot_sim_ws` gains a build-time dep on `cucumber_msgs` (must build
  `ros2_ws` first and source it before building `agrobot_sim_ws`); couples the
  two workspaces.

> Recommendation: **Option A**. Confirm before coding WP4/WP5 — the rest of the
> plan assumes A; switching to B only moves paths, not design.

---

## 5. Work packages

### WP1 — TF back-projection to `base_link`  *(camera frame → arm-ready)*
**Goal:** `cucumber_depth_node` publishes `centroid_xyz` in `base_link`.

**Files:** `cucumber_depth_node.py`, `perception.yaml`,
`cucumber_perception/package.xml`.

**Tasks**
- Add `tf2_ros.Buffer` + `TransformListener` in `__init__`.
- New helper `_to_base_frame(header, x, y, z) -> (Point, frame_id, ok)`:
  `lookup_transform(target_frame, camera_frame, header.stamp)` with
  `tf_timeout_s`; on `ExtrapolationException`/`LookupException` fall back to the
  latest available transform, then (if `fallback_to_camera_frame`) to the camera
  frame.
- Transform the centroid `PointStamped` (`tf2_geometry_msgs.do_transform_point`).
- Set `Depth3DResult.header.frame_id` to the resolved frame; log once whether
  base-frame lookup succeeded.
- Keep mask/centroid math unchanged (no accuracy drift).
- package.xml: add `exec_depend` `tf2_ros`, `tf2_geometry_msgs`.

**Verify**
- `ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame` resolves.
- `/cucumber/depth_result` → `header.frame_id: base_link`, non-zero, plausible
  XYZ; camera frame → base frame magnitude sane vs tray distance (~0.5 m).
- Unit: `_to_base_frame` with a mocked buffer (identity + a known offset).

---

### WP2 — Attach grasp pose to `GradeResult`
**Goal:** the graded cucumber's `pick_xyz` + `pick_angle_rad` are populated.

**Files:** `cucumber_analysis_node.py`, `perception.yaml`.

**Tasks**
- Subscribe `/cucumber/depth_result`; cache `(instance_id, Point, tilt, stamp)`.
- In `_publish_grade`, look up the freshest depth result ≤ `grasp_max_age_s` old
  (match `instance_id` when available). Populate `pick_xyz` / `pick_angle_rad`.
- If none fresh → leave zeros **and** append `no_grasp` to flags.
- Keep the latch/re-arm logic untouched (still one grade per cucumber).

**Verify**
- `/cucumber/grade_result` shows real `pick_xyz` after a settle; `no_grasp` when
  depth node is stopped.
- Unit: freshness + instance matching; missing-depth ⇒ zeros + `no_grasp`.

---

### WP3 — Perception scan latch
**Goal:** sort_controller can freeze perception during SORTING.

**Files:** `cucumber_seg_node.py`, `cucumber_analysis_node.py`,
`perception.yaml`.

**Tasks**
- `cucumber_seg_node` subscribes `/cucumber/scan_enable` (`std_msgs/Bool`,
  default true); when false, skip inference/publishing (cheap idle).
- `cucumber_analysis_node` ignores detections while scan disabled (belt-and-braces
  against in-flight messages) — or relies on the resulting detection-loss reset;
  pick one and document.
- package.xml already has `std_msgs`.

**Verify**
- `ros2 topic pub /cucumber/scan_enable std_msgs/Bool "{data: false}"` stops
  `/cucumber/detections`; `true` resumes.

---

### WP4 — `moveit_interface.py` (`plan_to_pose`)
**Goal:** plan/execute to a `PoseStamped` via a **pose constraint**.

**Location:** per §4 (Option A: `cucumber_control/moveit_interface.py`).

**Tasks**
- Port the reusable parts of `pick_place.py`:
  - `plan_to_pose(group, pose: PoseStamped, ee_link="tcp_link", pos_tol=0.01,
    ang_tol=0.1, vel=0.3, acc=0.3, plan_only=False) -> bool`
    using `PositionConstraint` (sphere region of `pos_tol`) +
    `OrientationConstraint` (`ang_tol`), both in `pose.header.frame_id`
    (`base_link`), `link_name = ee_link`.
  - `plan_to_joints(group, names, values, tol)` (named poses: grading/rest).
  - `gripper(state)` via `/gripper_group_controller/follow_joint_trajectory`.
  - `publish_scene()` + `allow_table_collisions()` (ported from
    `pick_place.setup_scene`/`_allow_pick_collisions`).
  - Named joint poses + gripper presets (single source, mirror `agrobot.srdf`).
- Add a small CLI smoke entry (`ros2 run cucumber_control moveit_smoke`) that
  plans to a hardcoded reachable `base_link` xyz for IK verification.

**Verify**
- `ros2 run cucumber_control moveit_smoke` → MoveIt finds a plan and the arm
  moves (RViz). Try 3 xyz points inside the tray workspace.
- If KDL fails repeatedly → enable TRAC-IK fallback (see Risks).

---

### WP5 — `sort_controller` FSM
**Goal:** own the grade→sort loop and the scan latch.

**Location:** per §4 (Option A: `cucumber_control/sort_controller.py`).

**State machine**
```
INIT     → wait MoveIt/JTC; move to SCANNING pose; partial_open; publish scene; SCANNING
SCANNING → scan_enable=true; wait for fresh GradeResult (pick_xyz valid, no no_grasp, conf ≥ floor)
            → SORTING
SORTING  → scan_enable=false (latch)
            pre_grasp(pick_xyz + approach_z, yaw=pick_angle_rad) → plan_to_pose
            grasp(pick_xyz)                                      → plan_to_pose
            close gripper                                        → JTC
            lift(pick_xyz + lift_z)                              → plan_to_pose
            above_bin(grade)                                     → plan_to_pose
            open gripper                                         → JTC
            retreat / return to SCANNING pose                    → plan_to_pose|joints
         → SCANNING (next cucumber)
```
**Params**
- `scan_pose=scanning`, `ee_link=tcp_link`
- `approach_height_m=0.08`, `lift_height_m=0.10`, `drop_clearance_m=0.08`
- `grasp_depth_offset_m=0.0`, `yaw_from_pick_angle=true`
- `pos_tol=0.01`, `ang_tol=0.1`, `vel=0.3`, `acc=0.3`
- `confidence_floor=0.5`, `scan_enable_topic=/cucumber/scan_enable`
- `bin_map={A: grade_a, B: grade_b, C: grade_c}`
- bin coords mirror `scene_setup.py` (`TABLE_*`, `BINS`)

**Safety**
- No GradeResult, stale grade, `no_grasp` flag, or `pick_xyz` ≈ 0 ⇒ stay SCANNING.
- Never plan from a zero/invalid pose; log and re-arm on plan failure.

**Verify**
- Unit (ROS-free): FSM transition table, yaw→quaternion, pre-grasp/lift/above-bin
  pose math, "invalid grade ⇒ no motion".
- Runtime: `/cucumber/grade_result` → arm executes full cycle → returns to
  grading; `/cucumber/scan_enable` goes false during SORTING.
- Multi-cycle: place a 2nd cucumber → second sort; no re-trigger on the same one.

---

### WP6 — Launch + wiring
**Files:** `cucumber_control/launch/sort_demo.launch.py` (standalone),
`cucumber_bringup/launch/module1_only.launch.py` (add `with_sort:=false` for now;
Week 4 wires the full-system launch), `run_module1.sh` (kill `sort_controller`).

**Verify**
- `with_sort:=true` brings up camera + perception + sort_controller + MoveIt and
  performs a cycle; default unchanged (no regression).

---

### WP7 — Docs + logs
- `WEEK_3_LOG.md` (after implementation, mirroring Week 2 log style).
- Update `PLAN.md` Week 3 checkboxes, `README.md` §3/§5 with the sort run +
  verification commands, `ros2_ws/README.md` (new topics/params).
- Note build order if Option B is chosen.

---

## 6. Risks & mitigations (Week 3 specific)

| Risk | Mitigation |
|---|---|
| `camera_link` in URDF ≠ driver's `camera_link` (mount fudge) | Verify with `tf2_echo`; if it differs, add a static transform or set `camera_frame` to the driver root and re-check. |
| TF extrapolation on the detection stamp | Fall back to latest transform; `tf_timeout_s`; use detection `header.stamp`. |
| KDL IK fails / flips on some grasp poses | Orientation tolerance, seeded start pose, multiple attempts; fall back to TRAC-IK plugin (`kinematics.yaml`). |
| `pick_xyz` in base frame is slightly off / noise in depth | Median-pooled depth already; clamp z to tray plane ±ε; grasp depth offset param. |
| Grasp orientation ambiguity | Yaw only from `pick_angle_rad`; keep gripper vertical (PLAN risk). |
| Stale grade triggers motion after cucumber moved | Freshness window (`grasp_max_age_s`); scan latch; require valid `pick_xyz`. |
| Table/bin collisions reject pick approach | Reuse `allow_table_collisions()` (ACM) from `pick_place`. |

---

## 7. Verification checklist (end of Week 3)

```bash
# build
cd Module_2/agrobot_sim_ws && source /opt/ros/humble/setup.bash && colcon build --symlink-install
cd ../ros2_ws              && source /opt/ros/humble/setup.bash && colcon build --symlink-install

# run
cd Module_2/ros2_ws && ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh with_sort:=true

# observe
ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame
ros2 topic echo /cucumber/depth_result     # frame_id: base_link
ros2 topic echo /cucumber/grade_result     # pick_xyz non-zero, pick_angle_rad set
ros2 topic echo /cucumber/scan_enable      # false during SORTING
```

- [ ] `py_compile` + `colcon build` clean for `cucumber_perception`,
      `cucumber_control`, `cucumber_bringup`.
- [ ] Unit tests pass: TF helper, grasp attach, FSM transitions, pose math.
- [ ] `moveit_smoke` reaches an arbitrary reachable xyz.
- [ ] Full loop in RViz: cucumber → stabilise → grade → IK pick → correct bin →
      return grading.
- [ ] Two consecutive cycles without a forced relaunch.
- [ ] No regression: `with_sort:=false` behaves exactly as Week 2.

---

## 8. Suggested order

WP1 → WP2 → WP3 (perception, independently testable) → WP4 (IK interface) →
WP5 (FSM) → WP6 (launch) → WP7 (docs). WP1–WP3 can be validated with the camera
and a live cucumber before any arm work.
