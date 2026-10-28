# Cucumber Sorting Robot — ROS 2 Architecture & Design

> Module 2 of the cucumber grading/sorting FYP. ROS 2 Humble. This document
> covers the **design, data flow, perception, motion (MoveIt IK + numeric IK),
> and the launch manual**. Companion to `README.md` (build/run/how-to-verify).

---

## 1. Big picture

The system is a **perceive → grade → grasp → sort** loop around a 6R cobot
("cocoabot", `final_arm.urdf`) with a parallel gripper and an Orbbec Gemini RGB-D
camera mounted on the wrist (`camera_link` is a fixed child of `link_5`).

A cucumber is placed on the tray; the camera sees it, a YOLOv11-seg model detects
and segments it, Module 1 code grades it (curvature + colour + defects → A/B/C),
a depth node back-projects its mask centroid to a 3D `base_link` point, and a
controller FSM drives the arm to grasp it and drop it into the matching bin.

The core design invariant is **"no valid grade = no motion"**: perception only
publishes a `GradeResult` when it has a confident, settled, graspable target, and
the controller refuses to move unless that grade passes a safety gate.

```
                    ┌────────────────────────── PERCEPTION ──────────────────────────┐
 camera (orbbec)    │   cucumber_seg_node     cucumber_analysis_node                  │
 /camera/color ─────┼─▶ YOLOv11-seg  ──────▶  StabilityGate ─▶ Module1 grade ──┐      │
 /camera/depth ─────┼───┐ (best instance)      (freeze ROI)      (A/B/C)        │      │
 /camera/color_info ┼───┤   │                       ▲                            │      │
                    │   │   └── cucumber_depth_node ─┼──── Depth3DResult ────────┘      │
                    │   │       (back-project mask→XYZ, TF→base_link)                  │
                    └───┼──────────────────────────────────────────────────────────────┘
                        │
                        │  /cucumber/detections · /cucumber/depth_result
                        ▼  /cucumber/grade_result (grade + pick_xyz + pick_angle)
        ┌───────────────────────────── CONTROL ─────────────────────────────┐
        │  system_ready (latched gate)  ·  arm_home (home/rest lifecycle)   │
        │  controller FSM (SCANNING → SORTING):                             │
        │     demo_controller       hardcoded joints, direct JTC            │
        │     autonomous_controller simple numeric IK (arm_ik), direct JTC  │
        │     sort_controller       MoveIt IK (moveit_interface)            │
        └──────────────────────────────┬────────────────────────────────────┘
                                        │ FollowJointTrajectory actions
                                        ▼
              ros2_control controllers (arm_group_controller / gripper_group_controller)
                                        │ /joint_states
                                        ▼
              hardware.launch → robot_arm_controller → bus servos (physical arm)
```

---

## 2. Packages

| Package | Role |
|---|---|
| `cucumber_msgs` | 6 custom messages (contract below) |
| `cucumber_perception` | `cucumber_seg_node`, `cucumber_analysis_node`, `cucumber_depth_node`, `stability.py`, `module1.py` shim |
| `cucumber_control` | controllers + `moveit_interface.py`, `arm_ik.py`, `arm_home.py`, `system_ready.py`, `pose_utils.py` |
| `cucumber_bringup` | top-level launch files that wire camera + perception + arm + controller |

Module 1 analysis (curvature/colour/defects/grading) is **reused, not copied**:
`cucumber_perception/module1.py` puts `Module_1/scripts` on `sys.path`, then the
analysis node imports `grading`, `color_analysis`, `curvature_analysis`,
`defect_analysis`, and `mask_utils` by bare name.

```python
# module1.py — exposes Module_1 as an importable library
@lru_cache(maxsize=1)
def module1_scripts_dir() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "Module_1" / "scripts"
        if (candidate / "config.py").is_file():
            return candidate
    return None
```

---

## 3. Topic / message contract

All cucumber topics are namespaced under `/cucumber`.

| Topic | Type | Producer → consumer | Notes |
|---|---|---|---|
| `/camera/color/image_raw` | `Image` (rgb8) | orbbec → seg/depth | MJPG→RGB888 upstream |
| `/camera/depth/image_raw` | `Image` (16UC1) | orbbec → depth | `depth_registration:=true` |
| `/camera/color/camera_info` | `CameraInfo` | orbbec → depth | intrinsics K |
| `/cucumber/detections` | `CucumberDetection` | seg → analysis/depth | best instance only; ROI+alpha carries mask |
| `/cucumber/depth_result` | `Depth3DResult` | depth → analysis | XYZ in `base_link` + tilt |
| `/cucumber/curvature_result` | `CurvatureResult` | analysis → debug | category + ratio |
| `/cucumber/colour_result` | `ColourResult` | analysis → debug | grade + yellow/green/glare % |
| `/cucumber/defect_result` | `DefectResult` | analysis → debug | rot/scar % |
| `/cucumber/grade_result` | `GradeResult` | analysis → controller | **grade + `pick_xyz` + `pick_angle_rad`** |
| `/cucumber/vis_frame` | `Image` (bgr8) | seg → rqt/RViz | annotated (opt-in) |
| `/cucumber/depth/vis_frame` | `Image` (bgr8) | depth → rqt/RViz | XYZ overlay (opt-in) |
| `/cucumber/scan_enable` | `Bool` | controller → seg+analysis | **scan latch**: false while SORTING |
| `/cucumber/system_ready` | `Bool` (latched) | system_ready → arm_home/controller/hardware | startup gate |

`GradeResult` is the pivotal message — it fuses grading and grasp:

```
string grade            # A | B | C
geometry_msgs/Point pick_xyz        # base_link, metres
float32 pick_angle_rad             # tray yaw for the gripper
float32 confidence
string[] flags                      # no_grasp | low_confidence | incomplete_analysis
```

---

## 4. Deep dive — autonomous perception

### 4.1 Detection (`cucumber_seg_node`)

Subscribes colour, runs the Module-1 **YOLOv11-seg** model, and publishes a
**single highest-confidence instance** — never a list — with the full-res mask
transported as the ROI's alpha channel.

Key design choices:

1. **Single instance** — the FSM assumes one cucumber per cycle.

```python
best_idx = int(np.argmax(detections["conf"]))
detection = self._build_detection(detections, best_idx, frame, result, msg.header)
```

2. **Mask cleaning** — reuses Module 1 `mask_utils.clean_mask` (largest
   connected component + hole fill) so spurs don't distort downstream geometry.

3. **ROI = the mask, not the box** — crop to the tight mask extent (+pad), and
   embed the mask in the BGRA alpha channel so the full-res mask is never sent.

```python
roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
roi_bgra[:, :, 3] = crop_mask          # alpha = binary mask
out.roi_bgra = roi_bgra.reshape(-1).tobytes()
```

4. **Centroid/area precomputed once** (`float64` mean) so downstream nodes never
   re-compute them from pixels.

5. **Throttling & latches** — `process_rate_hz` caps cadence; `scan_enable` and
   `pause_after_grade_s` let the controller idle YOLO while the arm moves.

### 4.2 Stability gate (`stability.py`)

A ROS-free class that only lets analysis run on a **settled** target — the
cucumber must be still for `settle_frames` consecutive frames. This is what makes
the frozen ROI a *real* measurement rather than a motion-blurred one.

```python
def update(self, centroid, area, now) -> bool:
    if self._prev is None:                  # fresh track, never settles immediately
        self._prev = (centroid, area); self._count = 1; self._track_start = now
        return False
    prev_centroid, prev_area = self._prev
    disp = math.hypot(centroid[0]-prev_centroid[0], centroid[1]-prev_centroid[1])
    area_frac = abs(area - prev_area) / max(prev_area, 1)
    self._count = self._count + 1 if (disp <= self.eps_centroid_px
                                      and area_frac <= self.eps_area_frac) else 1
    self._prev = (centroid, area)
    if self._count >= self.required_frames:   return True
    if self.timeout_s > 0 and (now - self._track_start) >= self.timeout_s:
        return True                            # never-settles fallback
    return False
```

The thresholds are deliberately lenient: `detection_lost_s` (0.8 s) must exceed
the real YOLO period (~0.3–0.5 s on the Jetson Orin), or the counter resets
between every detection and no grade is ever produced.

### 4.3 Analysis & grading (`cucumber_analysis_node`)

Pipeline: **DETECT → STABILIZE → CROP (freeze) → ANALYZE → GRADE**.

- The settled detection's ROI is frozen and used directly (no live re-crop).
- Three Module-1 analysers run, each **fault-tolerant**: if a dependency is
  missing the criterion is reported `UNKNOWN` and grading adds
  `incomplete_analysis` rather than crashing.

```python
curv_metrics = self._analyze_mask(crop_mask, roi_bgr=crop_bgr)   # skan/skimage
color        = self._grade_cucumber(np.ascontiguousarray(roi))   # colour zones
defects      = self._analyze_defects(crop_bgr, crop_mask, model) # rot/scar seg
grade, flags = self._assign_grade(curv_cat, color_grade, defects_cat, conf)
```

- **Grasp fusion**: the grade carries a grasp target only if a *fresh* depth
  point exists **and** it is in the arm frame (`base_link`). Otherwise
  `pick_xyz = 0` + `no_grasp` flag → the controller will not move.

```python
grasp = self._fresh_grasp()      # depth < grasp_max_age_s and frame == grasp_frame
if grasp is not None:
    out.pick_xyz.x, out.pick_xyz.y, out.pick_xyz.z = grasp["x"], grasp["y"], grasp["z"]
    out.pick_angle_rad = grasp["tilt"]
else:
    out.pick_xyz.x = out.pick_xyz.y = out.pick_xyz.z = 0.0
    out.flags.append("no_grasp")
```

- **Latch & re-arm**: after a grade the node latches and only re-arms once the
  detection has been absent for `rearm_gap_s` (models the scan latch).

### 4.4 Depth back-projection (`cucumber_depth_node`)

Turns the 2D mask centroid into a 3D `base_link` grasp point:

```
Z = median depth over mask pixels (m)
X = (u - cx) * Z / fx
Y = (v - cy) * Z / fy
```

```python
z = float(np.median(d[valid]))                    # median-pool, not single pixel
u, v = float(msg.centroid_x), float(msg.centroid_y)
x = (u - self._cx) * z / self._fx
y = (v - self._cy) * z / self._fy
```

- The raw point is computed in `camera_color_optical_frame`, then TF-transformed
  to `target_frame` (default `base_link`) using the full
  `camera_color_optical_frame → … → base_link` chain (camera mounted on `link_5`).

```python
transform = self._tf_buffer.lookup_transform(target, camera_frame, header.stamp, ...)
out = do_transform_point(pt, transform)          # -> base_link coordinates
```

- **Tilt** = major-axis orientation of the mask via PCA (covariance eigenvector),
  wrapped to `[-π/2, π/2]`. This becomes the gripper yaw.

```python
cov = np.cov(pts.T); eigvals, eigvecs = np.linalg.eigh(cov)
vx, vy = eigvecs[:, int(np.argmax(eigvals))]
angle = math.atan2(vy, vx)
```

---

## 5. Deep dive — motion: MoveIt IK vs. simple numeric IK

There are **three motion strategies** in this repo, reflecting the project's
evolution from "real MoveIt IK" to a "viva demo" that removes the MoveIt
dependency:

| Controller | IK / planning | Arm drive | Used by |
|---|---|---|---|
| `sort_controller` | **MoveIt IK** (`plan_to_pose`) | MoveIt → `/move_action` → JTC | `module1_only.launch.py` `with_sort:=true` |
| `autonomous_controller` | **Simple numeric IK** (`arm_ik.solve_ik`) | direct JTC (no MoveIt) | `autonomous.launch.py` |
| `demo_controller` | none (hardcoded joints) | direct JTC (no MoveIt) | `demo.launch.py` |

All three end at the same `ros2_control` `FollowJointTrajectory` action servers:

```
/arm_group_controller/follow_joint_trajectory     (joint_1..4, joint_5, tcp_joint)
/gripper_group_controller/follow_joint_trajectory (right_gripper_joint)
```

(`left_gripper_joint` is a URDF `<mimic>` of the right — only the right is commanded.)

### 5.1 MoveIt IK (`moveit_interface.py`)

The interface wraps a caller-owned node and creates `ActionClient`s for MoveIt's
`/move_action` (`MoveGroup` action) and the gripper JTC. It never publishes a
planning scene — drop positions are hardcoded *joint* poses, not Cartesian bins.

Two motion styles:

- **`plan_to_pose`** — the only path that uses IK. It builds a `MotionPlanRequest`
  with a `PositionConstraint` (a sphere bounding volume around the target) and an
  `OrientationConstraint`.

```python
def plan_to_pose(self, pose, pos_tol=0.01, ang_tol=0.1, constrain_orientation=True):
    req = MotionPlanRequest()
    req.group_name = self._arm_group
    req.num_planning_attempts = 10
    req.allowed_planning_time = 5.0
    req.max_velocity_scaling_factor = self._vel      # 0.3
    req.max_acceleration_scaling_factor = self._acc  # 0.3
    req.goal_constraints.append(self._pose_constraints(pose, pos_tol, ang_tol, ...))
    return self._send(req, plan_only)

# PositionConstraint: end-effector (tcp_link) inside a sphere of radius pos_tol
pc.link_name = self._ee_link
sphere.type = SolidPrimitive.SPHERE
sphere.dimensions = [float(pos_tol)]
pc.constraint_region = bv
```

- **`plan_to_joints` / `arm_to`** — plans to a named joint configuration
  (`scanning`, `rest`, `sort_to_bin_a/b/c`) via `JointConstraint`s with ±0.01 rad
  tolerance.

```python
ARM_POSES = {
    "rest":          [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning":      [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920, 0.3491, 0.0698],
}
```

`sort_controller` uses `plan_to_pose` for the grasp and `arm_to` for everything
else:

```python
steps = [
    ("open gripper",   lambda: self._iface.gripper(self._gripper_open)),
    ("pre-grasp",      lambda: self._go(x, y, z + self._approach, yaw, "pre-grasp")),
    ("grasp",          lambda: self._go(x, y, z + self._grasp_offset, yaw, "grasp")),
    ("close gripper",  lambda: self._iface.gripper_to([self._gripper_close_rad])),
    ("lift",           lambda: self._go(x, y, z + self._lift, yaw, "lift")),
    ("sort to bin",    lambda: self._iface.arm_to(sort_pose)),
    ("open gripper",   lambda: self._iface.gripper(self._gripper_open)),
]
```

The gripper-down orientation is derived from `pick_angle_rad` with a fixed roll
of π (`pose_utils.down_yaw_quaternion`).

### 5.2 Simple numeric IK (`arm_ik.py`)

A ROS-free, pure-NumPy IK used by `autonomous_controller`. It models the arm as a
6R chain with the DH-like transforms taken verbatim from `final_arm.urdf`:

```python
_JOINT_DEFS = [  # (origin xyz, rpy, axis)
    ([0.0, 0.0, 0.0627], [0.0, 0.0, 0.0], [0.0, 0.0, 1.0]),        # joint_1  yaw
    ([0.0, 0.0, 0.058],  [0.0, 0.0, 0.0], [0.0, 1.0, 0.0]),        # joint_2  pitch
    ([-0.291, 0.0, 0.0], [1.5708, 0.0, -1.5708], [-1.0, 0.0, 0.0]),# joint_3  pitch
    ...
]

def fk(angles):  # 4x4 TCP pose via product-of-exponentials
    m = np.eye(4)
    for (origin, rpy, axis), ang in zip(_JOINT_DEFS, angles):
        m = m @ _tf(origin, rpy) @ _axis_rot(axis, ang)
    return m
```

`solve_ik` targets the **TCP position** (not orientation), solving only the first
four joints (base yaw + three parallel pitch joints) with **damped least squares
on a finite-difference Jacobian**, pinning `joint_5` / `tcp_joint` (gripper
roll/yaw) at fixed values:

```python
def solve_ik(target, seed=None, fixed=None, max_iter=300, tol=1e-5, damping=0.01):
    q = np.array(seed if seed is not None else DETECT_POSE, dtype=float)
    variable = [i for i in range(6) if i not in fixed]   # default {4:0, 5:0}
    for _ in range(max_iter):
        residual = target - fk_position(q)
        if np.linalg.norm(residual) < tol: return q, True
        jac = np.zeros((3, len(variable)))
        for k, i in enumerate(variable):                 # finite-difference Jacobian
            q_plus = q.copy(); q_plus[i] += step_h
            jac[:, k] = (fk_position(q_plus) - fk_position(q)) / step_h
        a = jac @ jac.T + damping * np.eye(3)            # damped least squares
        q[variable] += jac.T @ np.linalg.solve(a, residual)
        np.clip(q, limits[:, 0], limits[:, 1], out=q)    # respect joint limits
    return q, False
```

Because the three pitch joints are parallel, a 3-DOF position target has a
well-conditioned 4-joint solution; DLS handles the remaining redundancy and keeps
the solution near the seed. The controller then feeds the resulting joints
directly to the JTC server (no `move_group`, no collision checking):

```python
# autonomous_controller._sort
pre  = self._ik_joints(x, y, z + self._approach_z)   # approach from above
pick = self._ik_joints(x, y, z)                      # descend to the cucumber
```

### 5.3 Why two IK paths exist

- `sort_controller` + `moveit_interface` is the "proper" approach: MoveIt plans
  with full kinematics, and the pose is constrained in position *and*
  orientation.
- `autonomous_controller` + `arm_ik` was added for the **viva demo** to remove
  the `move_group`/planning-scene dependency and make the grasp deterministic and
  fast; it intentionally skips collision checking.

Both read the exact same perception contract (`GradeResult.pick_xyz` +
`pick_angle_rad`), so the perception side is agnostic to which motion stack runs.

---

## 6. Control & safety design

### 6.1 Safety gate before any motion (`pose_utils.actionable_grade`)

```python
def actionable_grade(grade, confidence, flags, x, y, z, conf_floor):
    if "no_grasp" in (flags or []):        return False, "no_grasp"
    if confidence < conf_floor:            return False, "low_confidence"
    if grade_to_bin(grade) is None:        return False, "unknown_grade"
    if not is_valid_pick(x, y, z):         return False, "invalid_pick"
    return True, ""
```

### 6.2 Scan latch

The controller publishes `/cucumber/scan_enable`. During SORTING it flips false so
the seg node idles and the analysis node drops its settle/latch state — preventing
the arm's own motion (or the same cucumber) from re-triggering a grade mid-sort.

### 6.3 Startup readiness (`system_ready`)

Publishes a **latched** `/cucumber/system_ready` only after observation-only
checks pass: arm (`/move_action` + JTC servers + live `/joint_states`), camera
(publishers + ≥1 colour frame), perception (seg/depth/analysis publishers), and
optionally TF (`camera_color_optical_frame → base_link`). `arm_home`,
`sort_controller`, and the real-servo bridge all block on this topic.

### 6.4 Homing & graceful shutdown (`arm_home`)

Startup: MoveIt-plans to `scanning` and sets the gripper `partial_open`.
Shutdown: drives the arm **directly to the controllers** (no MoveIt) back to
`rest`/`close` — fast and independent of `move_group`, which may already be
tearing down. `run_module1.sh` deliberately owns `arm_home`'s lifecycle so the
return-to-rest completes *before* the launch stack is killed.

---

## 7. Launch manual

### Scripts (top level, prefer these)

| Script | Launches | Motion |
|---|---|---|
| `run_module1.sh` | `module1_only.launch.py` (camera + perception + optional arm home/sort) | `sort_controller` iff `with_sort:=true` |
| `run_autonomous.sh` | `autonomous.launch.py` | `autonomous_controller` (numeric IK) |
| `run_demo.sh` | `demo.launch.py` | `demo_controller` (hardcoded) |

All three kill stale nodes, source `/opt/ros/humble` + `ORBBEC_WS` + `COCOABOT_WS`
+ this workspace, then run `ros2 launch`. Args pass through, e.g.
`./run_autonomous.sh conf:=0.6 confidence_floor:=0.5`.

### Launch files

| File | What it starts |
|---|---|
| `camera.launch.py` | Orbbec `gemini.launch.xml`; 640×480 colour @30, depth registered, IR/point-cloud off, TF on |
| `perception.launch.py` | `cucumber_seg_node` (+ optional `cucumber_analysis_node`, `cucumber_depth_node`) |
| `module1_only.launch.py` | camera + perception + cocoabot arm (MoveIt) + optional `arm_home`, `sort_controller`, `system_ready`; vision-first |
| `autonomous.launch.py` | camera + perception (depth on) + arm + `autonomous_controller` + `system_ready` |
| `demo.launch.py` | camera + perception (depth off) + arm + `demo_controller` + `system_ready` |
| `hardware.launch.py` | `ros_robot_controller` serial driver + `robot_arm_controller` bridge, held until `system_ready` |
| `sort_demo.launch.py` | `sort_controller` alone (assumes MoveIt + perception already up) |

Common launch args: `camera_name`, `weights`, `conf`, `process_rate_hz`,
`depth_registration`, `run_depth`, `with_arm`, `with_sort`, `hardware`,
`confidence_floor`, `arm_rviz`.

### Config files

| File | Node(s) | Highlights |
|---|---|---|
| `perception.yaml` | seg / analysis / depth | `imgsz/conf/iou`, settle epsilons, grasp frame, depth scale |
| `sort.yaml` | `sort_controller` | `scan_pose`, `approach/lift_height`, `pos_tol`, `gripper_close_rad` |
| `autonomous.yaml` | `autonomous_controller` | `scanning_pose`, bin poses, `approach_offset_z`, `ik_fixed_*`, gripper |
| `demo.yaml` | `demo_controller` | hardcoded `pick`, bin poses, gripper |

---

## 8. Key files index

```
ros2_ws/
├── run_{module1,autonomous,demo}.sh   # one-shot bringup scripts
├── scripts/verify_camera.sh           # topic/TF/rate checks
└── src/
    ├── cucumber_msgs/msg/*.msg        # 6 message contracts
    ├── cucumber_perception/
    │   ├── cucumber_seg_node.py        # YOLOv11-seg, single instance
    │   ├── cucumber_analysis_node.py   # stability gate + Module1 grade + grasp fusion
    │   ├── cucumber_depth_node.py      # mask→XYZ back-projection + TF
    │   ├── stability.py                # temporal settle gate (ROS-free)
    │   └── module1.py                  # Module_1 import shim
    ├── cucumber_control/
    │   ├── sort_controller.py          # MoveIt IK FSM
    │   ├── autonomous_controller.py    # numeric-IK FSM (viva)
    │   ├── demo_controller.py          # hardcoded FSM
    │   ├── moveit_interface.py         # MoveGroup wrapper (pose/joints)
    │   ├── arm_ik.py                   # FK + DLS numeric IK (ROS-free)
    │   ├── arm_home.py                 # home/rest lifecycle
    │   ├── system_ready.py             # latched readiness gate
    │   └── pose_utils.py               # grade gate, quaternion helpers (ROS-free)
    └── cucumber_bringup/launch/*.launch.py
```
