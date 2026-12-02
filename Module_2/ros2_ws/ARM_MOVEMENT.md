# Arm Movement — Depth → XYZ → `sort_controller` → MoveIt

> Scope: the **grade → grasp → sort** path only.
> This document deliberately excludes `autonomous_controller` (numeric IK) and
> `demo_controller` (hardcoded joints). It documents the MoveIt path:
> `sort_controller` + `moveit_interface`.

Companion documents: `ARCHITECTURE.md` (whole system), `README.md`
(build/run), `ERROR_HANDLING.md`.

---

## 1. The short version

```
Orbbec Gemini (wrist-mounted)
   │  colour + registered depth + camera_info
   ▼
cucumber_seg_node
   │  one best instance: ROI + mask in alpha + pixel centroid
   ▼
cucumber_depth_node
   │  mask median depth Z + pinhole X/Y + TF to base_link + PCA tilt
   ▼
cucumber_analysis_node
   │  stability gate → Module 1 grade → attach pick_xyz / pick_angle_rad
   ▼
GradeResult  (/cucumber/grade_result)
   │
   ▼
sort_controller
   │  safety gate → pick/pre-grasp/lift poses → named bin joint poses
   ▼
moveit_interface
   │  MoveGroup action for the arm, direct JTC for the gripper
   ▼
move_group → arm_group_controller → /joint_states
   │
   ▼
hardware bridge (optional) → bus servos
```

The single most important invariant:

> **No valid `GradeResult` = no arm motion.**

Perception only publishes a `pick_xyz` when it has a fresh, settled, base-frame
3D point. `sort_controller` re-checks the grade before moving.

---

## 2. Where depth and XYZ are produced

### 2.1 Camera setup

`cucumber_bringup/launch/camera.launch.py` starts the Orbbec driver with:

- `depth_registration:=true` — depth pixels are aligned to colour pixels, so the
  same `(u, v)` works for both streams.
- `publish_tf:=true` — the camera frames are published.
- Colour and depth are 640×480 / 640×400 (registered depth is resized by the
  depth node if it does not match colour exactly).

Relevant topics:

| Topic | Type | Purpose |
|---|---|---|
| `/camera/color/image_raw` | `sensor_msgs/Image` | YOLO input |
| `/camera/depth/image_raw` | `sensor_msgs/Image` (`16UC1` or `32FC1`) | depth in mm or m |
| `/camera/color/camera_info` | `sensor_msgs/CameraInfo` | intrinsics `fx, fy, cx, cy` |
| `/camera/color/camera_info` → `K[0], K[4], K[2], K[5]` | — | used by the depth node |

The camera is mounted on the wrist: `camera_link` is a fixed child of `link_5`
in `final_arm.urdf`. The full TF chain at runtime is approximately:

```
base_link → ... → link_5 → camera_link → camera_color_optical_frame
```

### 2.2 Detection → mask + centroid (`cucumber_seg_node.py`)

The segmentation node runs YOLOv11-seg and keeps only the **highest-confidence
instance**. It does not send the full-resolution mask. Instead:

- the mask is cleaned with Module 1's `mask_utils.clean_mask`
  (largest connected component + hole fill),
- the ROI is cropped to the tight mask extent (+ `roi_pad`),
- the mask is stored in the **alpha channel** of the BGRA ROI,
- `centroid_x`, `centroid_y` are computed once in **full-image pixel
  coordinates**,
- `bbox_x`, `bbox_y` locate that ROI in the full image.

`CucumberDetection` carries:

```
image_width, image_height
bbox_x, bbox_y, bbox_width, bbox_height
centroid_x, centroid_y        # full-res pixels
mask_area
roi_width, roi_height, roi_bgra   # alpha = mask
confidence
```

Relevant code: `cucumber_seg_node.py:212-278`.

### 2.3 Back-projection (`cucumber_depth_node.py`)

`cucumber_depth_node` turns the 2D centroid into a 3D point. It subscribes to
`/cucumber/detections`, `/camera/depth/image_raw`, and
`/camera/color/camera_info` (`cucumber_depth_node.py:117-129`).

#### Step 1 — get RGB intrinsics

```python
fx = K[0]; fy = K[4]; cx = K[2]; cy = K[5]
```

#### Step 2 — reconstruct the mask in full-image coordinates

The ROI is not the full image, so the mask pixels are offset by the bbox origin:

```python
ys, xs = np.nonzero(crop_mask)
gx = xs + bbox_x
gy = ys + bbox_y
```

#### Step 3 — pool depth over the mask

The depth image is `16UC1` (millimetres) or `32FC1` (metres):

```python
scale = 1.0 if encoding == "32FC1" else depth_scale   # default 0.001

d = depth[gy, gx] * scale
valid = (d > min_depth_m) & (d < max_depth_m)         # default 0.1 .. 3.0 m

z = median(d[valid])
```

Median pooling is deliberate: a single bad pixel (specular cucumber skin, edge
flying pixels) cannot move the target. If no pixel is in range, the node logs
and **publishes nothing** — there is no depth result for that detection.

#### Step 4 — pinhole back-projection

Using the mask centroid `(u, v)` and the pooled `Z`, in the camera optical
frame:

```
X = (u - cx) * Z / fx
Y = (v - cy) * Z / fy
Z = median depth over the mask
```

```python
u, v = centroid_x, centroid_y
x = (u - cx) * z / fx
y = (v - cy) * z / fy
```

Note: `X` and `Y` use the **centroid** pixel while `Z` is the **median over the
mask**. This is an intentional robust estimate, not the depth at the exact
centroid pixel.

#### Step 5 — transform to the arm base frame

The point is initially in `camera_color_optical_frame` (x right, y down, z
forward). It is transformed to `base_link` through the live TF tree:

```python
transform = tf_buffer.lookup_transform(
    target_frame,                 # "base_link"
    camera_frame,                 # "camera_color_optical_frame"
    header.stamp,
    timeout=Duration(seconds=tf_timeout_s),
)
out = do_transform_point(point_stamped, transform)
```

If the stamped lookup fails, the node retries with the latest available
transform. If TF is still unavailable and `fallback_to_camera_frame:=true`, it
publishes the raw camera-frame point with
`header.frame_id = "camera_color_optical_frame"`. The analysis node later
**rejects** that point because it is not in `base_link` (see §2.5).

Relevant code: `cucumber_depth_node.py:240-290`.

#### Step 6 — grasp yaw from the mask

The cucumber's in-plane orientation is the major axis of the mask, obtained
from the eigenvector of the pixel covariance:

```python
pts = column_stack([xs, ys])
pts -= mean(pts)
cov = np.cov(pts.T)
eigvals, eigvecs = np.linalg.eigh(cov)
vx, vy = eigvecs[:, argmax(eigvals)]
angle = atan2(vy, vx)
# wrap to [-pi/2, pi/2]
```

This `tilt_angle_rad` is stored in `Depth3DResult` and later becomes
`GradeResult.pick_angle_rad`.

> The angle is measured in **image/pixel axes**, not in `base_link` axes. It is
> passed through as the gripper yaw about base Z. With a wrist-mounted camera
> looking down at the tray, this is a good approximation of tray yaw, but it is
> an approximation — not a TF-transformed orientation.

### 2.4 `Depth3DResult`

```
std_msgs/Header header           # frame_id = target_frame (normally base_link)
string instance_id
geometry_msgs/Point centroid_xyz # X, Y, Z in metres
float32 tilt_angle_rad
float32 depth_m                  # same Z
```

Published on `/cucumber/depth_result` (`cucumber_depth_node.py:308-321`).

### 2.5 Grasp fusion and the `no_grasp` safety flag

`cucumber_analysis_node` stores the latest `Depth3DResult` together with a
`time.monotonic()` receipt time (`_on_depth_result`, line 292). When it publishes
a grade it calls `_fresh_grasp()` (line 317):

```python
d = last_depth
if d is None:                                return None
if now - d["t"] > grasp_max_age_s:           return None   # default 0.5 s
if d["frame"] != grasp_frame:                return None   # default base_link
if all(abs(v) < 1e-9 for v in (x, y, z)):    return None   # unresolved
return d
```

The resulting `GradeResult` is either a real target:

```python
out.pick_xyz.x, out.pick_xyz.y, out.pick_xyz.z = x, y, z
out.pick_angle_rad = tilt
```

or a hard **no-grasp**:

```python
out.pick_xyz = (0, 0, 0)
out.pick_angle_rad = 0
out.flags.append("no_grasp")
```

`GradeResult` (`cucumber_msgs/msg/GradeResult.msg`):

```
std_msgs/Header header
string instance_id
string grade                 # A | B | C
geometry_msgs/Point pick_xyz # base_link, metres
float32 pick_angle_rad       # gripper yaw
float32 confidence
string[] flags               # no_grasp | low_confidence | incomplete_analysis
```

---

## 3. `sort_controller` — how the arm is driven

File: `cucumber_control/cucumber_control/sort_controller.py`

### 3.1 State machine

```
INIT
  │  wait for /cucumber/system_ready
  │  wait for MoveIt /move_action and gripper JTC
  │  arm_to("scanning")
  ▼
SCANNING
  │  scan_enable = true
  │  wait for an actionable GradeResult
  ▼
SORTING
  │  scan_enable = false
  │  open gripper
  │  pre-grasp  (z + approach_height_m)
  │  grasp      (z + grasp_depth_offset_m)
  │  close gripper
  │  lift       (z + lift_height_m)
  │  arm_to("sort_to_bin_<grade>")
  │  open gripper
  ▼
SCANNING again (arm_to("scanning"))
```

Relevant code: `run()` at line 257, `sort()` at line 303.

### 3.2 Safety gate before any motion

`_take_grade()` (line 207) calls `pose_utils.actionable_grade`
(`pose_utils.py:61`). A grade is accepted only if **all** are true:

| Check | Rejection reason |
|---|---|
| `"no_grasp"` not in `flags` | `no_grasp` |
| `confidence >= confidence_floor` (default `0.5`) | `low_confidence` |
| grade is `A`, `B`, or `C` | `unknown_grade` |
| `pick_xyz` is finite and not `(0, 0, 0)` | `invalid_pick` |

If any check fails, the controller logs `Ignoring grade (...); not moving.` and
returns to waiting.

### 3.3 Pose construction

```python
x, y = pick_xyz.x, pick_xyz.y
z    = clamp_z(pick_xyz.z, tray_z, tray_z_tol)
yaw  = pick_angle_rad
sort_pose = "sort_to_bin_" + grade.lower()
```

Default parameters (`config/sort.yaml`):

| Parameter | Default | Meaning |
|---|---|---|
| `approach_height_m` | `0.08` | pre-grasp hover above the target |
| `lift_height_m` | `0.10` | lift after closing |
| `grasp_depth_offset_m` | `0.0` | extra depth offset at grasp |
| `tray_z` | `0.0` | expected tray plane in `base_link` |
| `tray_z_tol_m` | `0.03` | clamp range around the tray plane |
| `grasp_roll` | `3.14159` | gripper-down roll |
| `pos_tol_m` | `0.01` | MoveIt position tolerance |
| `ang_tol_rad` | `0.1` | MoveIt orientation tolerance |
| `velocity_scaling` | `0.3` | MoveIt max velocity factor |
| `accel_scaling` | `0.3` | MoveIt max acceleration factor |
| `confidence_floor` | `0.5` | minimum grade confidence |
| `gripper_open` | `open` → `0.7` rad | open before approach |
| `gripper_close_rad` | `0.3` rad | grasp closure (0.0 closed .. 0.7 open) |

`z` is clamped to `tray_z ± tray_z_tol_m` before offsets are applied:

```python
z = max(tray_z - tol, min(tray_z + tol, z))
```

This suppresses noisy depth heights but means **`tray_z` must match the real
tray height in `base_link`**; otherwise the arm will approach at the wrong
vertical offset.

Orientation is always gripper-down:

```python
down_yaw_quaternion(yaw, roll=grasp_roll)
# = RPY(roll=pi, pitch=0, yaw=pick_angle_rad)
```

So `pick_angle_rad` rotates the downward-pointing gripper about base Z.

### 3.4 Exact motion sequence

Each step is blocking; any failure aborts the sort and the FSM returns to the
scan pose.

| Order | Action | Motion call | Target |
|---|---|---|---|
| 1 | open gripper | `iface.gripper("open")` | direct gripper JTC, `0.7` rad |
| 2 | pre-grasp | `iface.plan_to_pose` | `(x, y, z + 0.08)`, yaw |
| 3 | grasp | `iface.plan_to_pose` | `(x, y, z + 0.0)`, yaw |
| 4 | close gripper | `iface.gripper_to([0.3])` | direct gripper JTC |
| 5 | lift | `iface.plan_to_pose` | `(x, y, z + 0.10)`, yaw |
| 6 | move to bin | `iface.arm_to("sort_to_bin_a/b/c")` | named joint pose |
| 7 | open gripper | `iface.gripper("open")` | drop cucumber |
| 8 | return to scan | `iface.arm_to("scanning")` | named joint pose |

The grasp and lift use **MoveIt IK** (`plan_to_pose`). The bin drop uses a
**hardcoded joint pose** (`arm_to`). There is no Cartesian bin target and no
planning-scene collision object.

### 3.5 Scan latch

While SORTING the controller publishes:

```
/cucumber/scan_enable = false
```

The segmentation and analysis nodes idle/reset their settle state, preventing
the moving arm (or the same cucumber) from producing another grade mid-sort.
On the next SCANNING cycle it publishes `true` again
(`sort_controller.py:223-227`).

---

## 4. `moveit_interface` — the motion backend

File: `cucumber_control/cucumber_control/moveit_interface.py`

`MoveItInterface` wraps the caller's ROS node and creates two action clients:

```python
ActionClient(node, MoveGroup, "/move_action")
ActionClient(node, FollowJointTrajectory,
             "/gripper_group_controller/follow_joint_trajectory")
```

It is **blocking**: every call spins the caller node until the action result
arrives, so the node must not be in another executor.

### 4.1 Two motion styles

| Method | Planning | Used for |
|---|---|---|
| `plan_to_pose(pose, ...)` | MoveIt IK: position + orientation constraints | grasp, pre-grasp, lift |
| `plan_to_joints(names, values, ...)` | MoveIt joint constraints | generic named joint pose |
| `arm_to(name)` | `plan_to_joints` with `ARM_POSES[name]` | scan / rest / bins |
| `gripper(state)` / `gripper_to(values)` | **No MoveIt** — direct JTC | open/close |

### 4.2 `plan_to_pose` — Cartesian IK

`sort_controller._go()` builds a `PoseStamped` in `base_link`, then calls:

```python
iface.plan_to_pose(
    pose,
    pos_tol=0.01,
    ang_tol=0.1,
    constrain_orientation=True,
)
```

`plan_to_pose` (`moveit_interface.py:107`) builds a `MotionPlanRequest` for
`arm_group`:

```python
req.group_name = "arm_group"
req.num_planning_attempts = 10
req.allowed_planning_time = 5.0
req.max_velocity_scaling_factor = 0.3
req.max_acceleration_scaling_factor = 0.3
```

and adds a single `Constraints` entry with:

**PositionConstraint** — the end effector must be inside a sphere:

```python
pc.header.frame_id = "base_link"
pc.link_name = "tcp_link"
sphere.type = SolidPrimitive.SPHERE
sphere.dimensions = [pos_tol]          # radius 0.01 m
bv.primitive_poses = [target_pose]     # sphere centred on target
```

**OrientationConstraint** — when `constrain_orientation=true`:

```python
oc.link_name = "tcp_link"
oc.orientation = target_pose.orientation   # RPY(pi, 0, yaw)
oc.absolute_x_axis_tolerance = 0.1 rad
oc.absolute_y_axis_tolerance = 0.1 rad
oc.absolute_z_axis_tolerance = 0.1 rad
```

So the TCP must arrive within **1 cm** of the target point and within **0.1
rad** of the downward, yaw-aligned orientation. If IK/planning fails, the call
returns `False` and `sort_controller` aborts the sort sequence.

### 4.3 `arm_to` — named joint poses

`arm_to("sort_to_bin_b")` plans to a joint configuration with ±0.01 rad
tolerance:

```python
ARM_POSES = {
    "rest":          [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning":      [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920, 0.3491, 0.0698],
}
```

The arm joints are:

```python
ARM_JOINTS = ["joint_1", "joint_2", "joint_3", "joint_4", "joint_5", "tcp_joint"]
```

Grade → bin mapping is implicit in the pose name:

| Grade | Pose | Physical bin |
|---|---|---|
| `A` | `sort_to_bin_a` | bin A |
| `B` | `sort_to_bin_b` | bin B |
| `C` | `sort_to_bin_c` | bin C |

### 4.4 Gripper — bypasses MoveIt

The gripper is driven directly on its JTC action:

```python
GRIPPER_JOINTS = ["right_gripper_joint"]

GRIPPER_POSES = {
    "open":         [0.7],
    "partial_open": [0.35],
    "close":        [0.0],
}
```

`gripper_to(values)` builds a single-point `JointTrajectory` with
`time_from_start = 1.0 s` and waits for `SUCCESSFUL`
(`moveit_interface.py:218-251`). The grasp closure is not the named `"close"`
state — `sort_controller` uses an explicit `gripper_close_rad` (default `0.3`)
so it can be tuned to the cucumber diameter. `left_gripper_joint` is a URDF
`<mimic>` of the right, so only `right_gripper_joint` is commanded.

### 4.5 How `_send` executes a plan

```python
goal = MoveGroup.Goal()
goal.request = req
goal.planning_options.plan_only = False
goal.planning_options.replan = True
goal.planning_options.replan_attempts = 3

send_goal_async → wait accepted → get_result_async → wait
ok = (result.error_code.val == 1)   # MoveItErrorCodes.SUCCESS
```

There is no direct `FollowJointTrajectory` call for the arm: MoveIt plans and
executes through its own controller (`arm_group_controller`).

---

## 5. Full chain to the physical arm

```
sort_controller
  │  MoveGroup action (/move_action)             arm poses
  │  FollowJointTrajectory action                gripper
  ▼
move_group (cocoabot_moveit_config)
  │  plans + executes arm_group trajectories
  ▼
ros2_control: arm_group_controller / gripper_group_controller
  │
  ├─ mock hardware (default MoveIt demo): publishes /joint_states
  │
  └─ hardware:=true:
        /joint_states
          → robot_arm_controller (bus-servo bridge)
          → /ros_robot_controller/bus_servo/set_state
          → ros_robot_controller serial driver
          → physical bus servos
```

Notes:

- The MoveIt stack comes from `cocoabot_ws` (`cocoabot_moveit_config`), which is
  treated as read-only.
- `hardware.launch.py` starts the serial board immediately but holds
  `robot_arm_controller` until `/cucumber/system_ready` is true, so the physical
  arm does not mirror boot-time joint states before MoveIt/camera/perception are
  up.
- `arm_home` uses the same MoveIt interface at startup (`scanning`,
  `partial_open`) but on shutdown drives the controllers directly without
  MoveIt.

---

## 6. Launching the sort path

Preferred one-shot script:

```bash
./run_module1.sh with_sort:=true
```

Add hardware:

```bash
./run_module1.sh with_sort:=true hardware:=true
```

Useful launch overrides:

```bash
./run_module1.sh with_sort:=true \
  sort_confidence_floor:=0.6 \
  sort_approach_height_m:=0.10 \
  sort_lift_height_m:=0.12
```

What `module1_only.launch.py` starts when `with_sort:=true`:

1. Orbbec camera (`camera.launch.py`)
2. Perception: seg + analysis + depth (`perception.launch.py`)
3. Cocoabot arm + MoveIt (`cocoabot_moveit_config/demo.launch.py`)
4. `arm_home` (unless disabled)
5. `sort_controller` with `config/sort.yaml` + launch overrides
6. `system_ready` gate
7. Optional `hardware.launch.py`

Standalone `sort_controller` (MoveIt and perception already running):

```bash
ros2 launch cucumber_control sort_demo.launch.py
```

---

## 7. Worked example

Assume perception produces:

```
grade          = "B"
confidence     = 0.87
pick_xyz       = (0.31, -0.12, 0.045)   # base_link, metres
pick_angle_rad = 0.42
flags          = []
```

With defaults:

```text
z        = clamp(0.045, 0.0, 0.03) = 0.030
yaw      = 0.42
pre-grasp = (0.31, -0.12, 0.110)
grasp     = (0.31, -0.12, 0.030)
lift      = (0.31, -0.12, 0.130)
bin       = sort_to_bin_b
```

Sequence:

1. `gripper("open")` → `right_gripper_joint = 0.7`
2. `plan_to_pose(pre-grasp)` → MoveIt IK, TCP within 1 cm, RPY(π, 0, 0.42)
3. `plan_to_pose(grasp)` → descend
4. `gripper_to([0.3])` → close on cucumber
5. `plan_to_pose(lift)` → raise
6. `arm_to("sort_to_bin_b")` → hardcoded joint pose
7. `gripper("open")` → release
8. `arm_to("scanning")` → next cycle

---

## 8. Observability and troubleshooting

### 8.1 Topics to watch

```bash
ros2 topic echo /cucumber/detections          # centroid, ROI, conf
ros2 topic echo /cucumber/depth_result        # X/Y/Z, frame_id, tilt
ros2 topic echo /cucumber/grade_result        # grade, pick_xyz, flags
ros2 topic echo /cucumber/scan_enable
ros2 topic echo /cucumber/system_ready
ros2 topic echo /joint_states
```

### 8.2 Common failure modes

| Symptom | Likely cause | Check |
|---|---|---|
| `pick_xyz = (0,0,0)` + `no_grasp` | no fresh depth result | `/cucumber/depth_result`, `grasp_max_age_s` |
| `no_grasp` with camera frame in depth result | TF `camera_color_optical_frame → base_link` failed | `ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame` |
| depth result exists but frame is wrong | `fallback_to_camera_frame` published camera frame; analysis rejects it | TF / `target_frame`, `grasp_frame` |
| low confidence rejection | grade confidence < floor | lower `confidence_floor` or improve lighting/conf |
| arm approaches at wrong height | `tray_z` / `tray_z_tol_m` do not match the real tray | measure tray `Z` in `base_link`, adjust `sort.yaml` |
| MoveIt fails at grasp | target unreachable / orientation infeasible | `/move_action` logs, `pos_tol_m`, `ang_tol_rad`, target point |
| gripper closes on air | `gripper_close_rad` too small | increase toward cucumber diameter |
| arm does not move at all | `system_ready`, MoveIt, or JTC not available | `sort_controller` startup logs |

### 8.3 Verify the depth math independently

```bash
ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame
ros2 topic info /camera/depth/image_raw --verbose
ros2 topic echo /camera/color/camera_info --once
```

Check that `depth_registration:=true`; without it, depth and colour pixels do
not correspond and the X/Y back-projection will be wrong.

---

## 9. Key files

| File | Role in arm movement |
|---|---|
| `cucumber_perception/cucumber_seg_node.py` | detection, cleaned mask, ROI, pixel centroid |
| `cucumber_perception/cucumber_depth_node.py` | median depth, back-projection, TF, tilt, `Depth3DResult` |
| `cucumber_perception/cucumber_analysis_node.py` | stability gate, grade, grasp fusion, `GradeResult` |
| `cucumber_control/sort_controller.py` | FSM, safety gate, pre-grasp/grasp/lift/bin sequence |
| `cucumber_control/moveit_interface.py` | MoveGroup pose/joint planning, gripper JTC, named poses |
| `cucumber_control/pose_utils.py` | actionability gate, `clamp_z`, gripper-down quaternion |
| `cucumber_control/config/sort.yaml` | all sort/height/tolerance parameters |
| `cucumber_perception/config/perception.yaml` | depth/TF/grasp freshness parameters |
| `cucumber_bringup/launch/module1_only.launch.py` | wires camera + perception + arm + sort |
| `cucumber_bringup/launch/hardware.launch.py` | joint-state → bus-servo bridge |

## Autonomous fingertip target

The autonomous controller aims the midpoint between the open finger ends at
`GradeResult.pick_xyz`. It first places that point `approach_offset_z` above
the target, then reaches the target and closes the fingers. Both positions use
the same point, attached to `link_5`, independently of `tcp_joint`.

`left_fingertip_xyz` and `right_fingertip_xyz` in `cucumber_control/config/autonomous.yaml`
are metre coordinates in the respective finger links. Their initial values
come from the centres of the CAD meshes' endmost 3 mm regions. They are estimates,
not physical measurements. The midpoint is calculated at the configured
`gripper_open` angle when the node starts; restart the node after calibration.
Logs show that point in `link_5` and each target in `base_link`.

Confirm fingertip placement and clearance on the real robot before relying on
these estimates. Closing moves the fingertips relative to the arm; the controller
does not compensate during closure. This change does not widen the gripper or
add orientation or collision planning. Other IK callers keep the original TCP
target unless they explicitly supply `grasp_point_link5`.
