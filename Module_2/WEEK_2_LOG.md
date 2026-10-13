# Module 2 — Week 2 Log

**Date:** 2026-10-06 / 2026-10-08 · **Focus:** arm start/stop poses, gripper states, real-joint bringup, CV stability gate → analysis → grade · **Status:** done

## 1. Arm start/stop behaviour

`agrobot_scene/arm_home` homes the arm when the launch starts and returns it on
shutdown:

| Phase | Action |
|---|---|
| Startup | MoveIt plan → **`scanning`** pose, then gripper → **`partial_open`** |
| Shutdown | Gripper → **`close`**, then direct-JTC trajectory → **`rest`** |

Scanning joints (deg → rad): `joint_1..5 = 0, 62, -69, -65, 0` (`tcp_joint = 0`).
The same values exist as an SRDF `scanning` group state; `rest` is all zeros.
Start/stop are exposed as launch args (`arm_start_pose`, `arm_stop_pose`).

## 2. Gripper `partial_open`

Added a third named gripper state between `close` and `open`:

| State | Joint value (both fingers) | Where |
|---|---|---|
| `close` | 0.0 rad | SRDF, `arm_home.py`, `pick_place.py` |
| **`partial_open`** | **0.35 rad** (half of the 0–0.7 travel) | SRDF, `arm_home.py`, `pick_place.py` |
| `open` | 0.7 rad | SRDF, `arm_home.py`, `pick_place.py` |

Gripper travel (URDF `left/right_gripper_joint`): `0 .. 0.7` rad, left mimics right.

## 3. Real joints (hardware bringup)

**Problem:** the arm moved in simulation but not on the real servos.

**Cause:** the MoveIt / ros2_control stack runs on `mock_components/GenericSystem`,
so executing a plan only updates `/joint_states`. There was no bridge from those
joint states to the physical bus servos.

**Reference:** the `cocoabot` stack (`ros2 launch cocoabot_bringup cocoabot.launch.py`)
drives its arm the same way — MoveIt on mock hardware, plus a
`robot_arm_controller` node that mirrors `/joint_states` onto the servos.

**Chain implemented (same approach):**

```
MoveIt -> arm_group_controller (mock) -> /joint_states
       -> agrobot_scene robot_hw -> /ros_robot_controller/bus_servo/set_state
       -> ros_robot_controller (serial, /dev/stm32 @ 1 Mbaud) -> bus servos
```

**Servo mapping** (`agrobot_scene/robot_hw.py`, mirrors the cocoabot reference;
pulses clamped to `0..1000`):

| Joint | Servo ID(s) | Notes |
|---|---|---|
| `joint_1` | 1 | |
| `joint_2` | 2, 3 | servo 3 inverted |
| `joint_3` | 4, 5 | servo 5 inverted |
| `joint_4` | 6 | |
| `joint_5` | 7 | |
| `right_gripper_joint` | 8 | `0..0.7` rad |
| `right_cutter_joint` | 9 | |

`robot_hw` only commands joints present in the incoming `/joint_states` message,
so nothing moves unless MoveIt asks for it.

## 4. How to run (real joints)

```bash
# 1. build (once) — needs agrobot_scene
cd Module_2/agrobot_sim_ws && source /opt/ros/humble/setup.bash && colcon build --symlink-install
cd ../ros2_ws              && source /opt/ros/humble/setup.bash && colcon build --symlink-install

# 2. run with hardware enabled
cd Module_2/ros2_ws
HARDWARE_WS=/home/robotic/workspaces/cocoabot_ws ./run_module1.sh hardware:=true
```

- `HARDWARE_WS` provides `ros_robot_controller` + `ros_robot_controller_msgs`
  (cocoabot / arduino workspace). Without it the controller is skipped and only
  sim runs.
- `hardware:=false` (default) keeps the original simulation-only behaviour.
- Start → `scanning` + gripper `partial_open`; Ctrl-C → gripper `close` + `rest`,
  now mirrored to the real arm.

Full guide: `Module_2/README.md` §3/§3b · arm-only: `agrobot_sim_ws/RUN_GUIDE.md` §4.

## 5. Files

- **New:** `agrobot_scene/agrobot_scene/robot_hw.py`,
  `cucumber_bringup/launch/hardware.launch.py`, `Module_2/README.md`,
  `Module_2/WEEK_2_LOG.md`; CV scope:
  `cucumber_perception/cucumber_perception/{cucumber_analysis_node.py,stability.py}`,
  `cucumber_perception/test/test_stability_gate.py`.
- **Changed:** `agrobot_scene/{setup.py,package.xml}` (`robot_hw` entry point +
  hardware deps), `arm_home.py` (gripper), `pick_place.py` (gripper presets),
  `agrobot.srdf` (`partial_open`), `module1_only.launch.py` (`hardware` arg),
  `run_module1.sh` (`HARDWARE_WS`), `RUN_GUIDE.md`; CV scope:
  `cucumber_perception/{setup.py,package.xml}`,
  `cucumber_perception/launch/perception.launch.py`,
  `cucumber_perception/config/perception.yaml`.

## 6. Verified

- `py_compile` + SRDF XML parse pass; `colcon build` of `agrobot_scene` and
  `cucumber_bringup` succeeds.
- `ros2 launch ... --show-args` lists `hardware`, `arm_start_gripper`,
  `arm_stop_gripper`, `robot_hw_duration`.
- `robot_hw` starts and resolves `ros_robot_controller_msgs`.
- Real hardware was **not** actuated during development (reference read-only).
- CV scope: `pytest` on `StabilityGate` = 6 passed (consecutive still frames,
  jump/area reset, reset, timeout fallback, inclusive ε); `py_compile` passes;
  `colcon build --packages-select cucumber_perception` succeeds;
  `ros2 launch cucumber_perception perception.launch.py --show-args` lists the
  settle args; `cucumber_analysis_node` starts, imports all Module 1 analysis
  modules and loads the defect model. End-to-end grade on a live cucumber not
  yet run (needs the camera / a placed cucumber).

## 6b. Week 2 CV scope — stability gate → analysis → grade

Completes the remaining PLAN.md Week 2 items, in a new node
`cucumber_perception/cucumber_analysis_node.py` that consumes
`/cucumber/detections` and implements **STABILIZE → CROP → ANALYZE → GRADE**.

**Stability gate** (`cucumber_perception/stability.py`, `StabilityGate`, ROS-free
and unit-tested): tracks the single detection frame-to-frame and reports
settled only after `settle_frames` consecutive frames whose centroid
displacement **and** mask-area change are both below their ε. Detection loss,
a centroid jump or an area jump resets the counter; a `settle_timeout_s`
fallback settles a stubborn track (PLAN.md risk mitigation). The first frame of
a track never settles, so **no crop on first detection**.

**Analysis + grade** — freezes the settled detection's ROI (from the message,
not a re-crop of a live frame) then reuses Module 1 as an imported library:
`analyze_mask()` (curvature) + `grade_cucumber()` (colour) + `analyze_defects()`
(defects, model loaded lazily) → `assign_grade()`.

Publishes:

| Topic | Type |
|---|---|
| `/cucumber/curvature_result` | `cucumber_msgs/CurvatureResult` |
| `/cucumber/colour_result` | `cucumber_msgs/ColourResult` |
| `/cucumber/defect_result` | `cucumber_msgs/DefectResult` |
| `/cucumber/grade_result` | `cucumber_msgs/GradeResult` (pick_xyz / pick_angle_rad = 0 placeholders, Week 3) |

A grade is **latched** after publishing and re-armed only once the detection has
been absent for `rearm_gap_s` — a local stand-in for the sort_controller scan
latch (Week 3) so a static cucumber is not re-graded every frame.

**Configurable settle params** (`config/perception.yaml`, node
`/cucumber_analysis_node`): `settle_frames` (N=5), `settle_eps_centroid_px`
(5.0), `settle_eps_area_frac` (0.05), `settle_timeout_s` (3.0),
`detection_lost_s` (0.3), `rearm_gap_s` (1.0), `load_defect_model` (true).

**Graceful degradation:** curvature needs `scikit-image` + `skan`, defects need
`supervision`. If a dependency is missing the node still runs and reports that
criterion UNKNOWN (grading then adds `incomplete_analysis`), instead of
crashing. Colour + grading have no heavy deps and always run.

**Environment (installed with permission, outside the repo):** added
`scikit-image`, `supervision` and `skan` to the system interpreter. pip's
resolver pulled `numpy` 2.2.6, which broke `cv_bridge`
(`AttributeError: _ARRAY_API not found`) — it is compiled against NumPy 1.x.
Pinned back to `numpy==1.26.4` (NumPy 1.x ABI), and upgraded `coverage`
(6.2 → 7.16) so `numba`/`skan` import. Verified: `cv_bridge`, `cv2`, `torch`,
`ultralytics`, `skimage`, `supervision`, `skan` all import; defect model loads.

## 6c. Inspection output — saved grade images

`cucumber_analysis_node` can write the per-grade analysis to disk for review:
`save_output_images` (default **false**; opt-in). One folder per graded cucumber
under `output_dir` (default `<repo>/Module_2/output/grading`, else
`~/agrobot_grading_output`):

```
<instance_id>/ roi.png  curvature.png  colour_zones.png  defects.png  summary.txt
```

`curvature.png` reuses Module 1's `plot_step_by_step`; `colour_zones.png` uses
`color_zone_overlay_bgr`; `summary.txt` records grade / confidence / flags plus
every metric. `Module_2/output/` is git-ignored.

## 6d. Depth back-projection node (`cucumber_depth_node`)

Week 3 first half, in the **camera frame only** (`base_link` TF + `pick_xyz`
still to come). Subscribes `/cucumber/detections`, `/camera/depth/image_raw`,
`/camera/color/image_raw`, `/camera/color/camera_info` and back-projects the mask
centroid using **median-pooled depth over the mask** (more robust than a single
centre pixel):

```
Z = median(depth[mask]);  X = (u - cx) * Z / fx;  Y = (v - cy) * Z / fy
```

Publishes `cucumber_msgs/Depth3DResult` on `/cucumber/depth_result` in
`camera_color_optical_frame` (`centroid_xyz`, `tilt_angle_rad` from the mask
major axis, `depth_m`) — mirrors the cocoa-pod bringup's live XYZ/distance feed.
Optional `cv2.imshow` window (`show_window`, default off). Requires
`depth_registration:=true` (now the camera default) so depth is pixel-aligned to
colour. Camera `color_fps`/`depth_fps` default 15; unused IR is off.

## 6e. Performance optimisation (Jetson Orin — no accuracy change)

The stack was thrashing the 7.4 GB Orin (stale nodes + a full-resolution mask on
the wire every frame). All changes below were verified to keep the **same
detections and grades** (synthetic depth result `(0.0284, 0.0004, 1.0000)` and
grade `B / STRAIGHT / A` identical before vs after):

- `run_module1.sh` now clears **every** stack node (seg/analysis/depth/camera/
  `robot_hw`/`arm_home`); previously only seg+camera were killed, leaking ~1 GB
  per rerun.
- `CucumberDetection` no longer carries the full-resolution mask (≈300 KB → ≈50
  KB): `centroid_x`/`centroid_y` (float64, lossless) + `mask_area` are computed
  once in `cucumber_seg_node`; the ROI alpha channel is the mask. `.tolist()` →
  `.tobytes()` and `np.asarray` → `np.frombuffer` (send 8.2 → 0.24 ms, receive
  28 → 0.04 ms).
- Viewer / IO defaults off (`publish_vis`, `show_window`, `save_output_images`);
  IR disabled; RViz opt-in (`arm_rviz`, default false). **Correction (Week 3):**
  camera fps must stay **30** — this device exposes no 15 fps profile, so the
  earlier "camera 15 fps" change made the driver loop on
  `checkConnectTimer: device not connected` (see `WEEK_3_LOG.md`, `README.md` §6).
- Defect stack (torch/CUDA, ~700 MB) is imported + loaded **lazily on the first
  grade** and freed after `defect_model_idle_unload_s` (30 s). Analysis-node idle
  RSS ≈1117 → ≈274 MB.
- Optional `pause_after_grade_s` (default 0.0 = off) idles YOLO while sorting.

**Module 1 integrity:** `analyze_mask()` / `grade_cucumber()` / `analyze_defects()`
**scoring logic is unchanged**. Only visualization/runtime touches were made —
`curvature_analysis.py` moved `matplotlib.pyplot` into the plotting functions
(lazy import), and `defect_analysis.py` gained an optional `include_vis` render
flag. No numeric/methodology lines changed (verified by diff).

## 7. Assumptions / open items

- Assumes the physical arm matches the cocoabot servo layout (IDs 1–9, pulse
  ranges). Verified only against the reference code, not on hardware yet.
- `left_gripper_joint` has no servo (mimic) — only `right_gripper_joint` is driven.
- `scikit-image` (curvature), `supervision` (defects) and their transitive deps
  are now installed; full analysis (curvature + colour + defects → grade) is
  wired. `numpy` is pinned to 1.26.4 to keep `cv_bridge` working.
- Grasp pose (`pick_xyz` / `pick_angle_rad`) is still a zero placeholder — Week 3.
- `cucumber_depth_node` publishes the 3D point in the camera frame; the
  `camera_optical → base_link` TF (so `pick_xyz` is arm-ready) is still TODO.

## 8. Next

- First powered test: confirm `scanning`/`rest` directions, then tune pulse
  offsets / directions if a joint is mirrored.
- Week 3: finish depth back-projection — TF `camera_optical → base_link` →
  `pick_xyz` + `pick_angle_rad`; MoveIt IK `plan_to_pose`; `sort_controller` FSM;
  grasp-sequence Cartesian poses.
