# Module 2 — Week 3 Log

**Date:** 2026-10-13 · **Focus:** depth→`base_link` TF, grasp in `GradeResult`,
`moveit_interface.plan_to_pose`, `sort_controller` FSM · **Status:** implemented,
build + unit tests green; live MoveIt/camera run pending

Plan: `WEEK_3_PLAN.md` (WP1–WP7). Master checklist: `PLAN.md` → Week 3.

---

## 1. Scope / new pieces

| Piece | Where |
|---|---|
| TF back-projection to `base_link` | `cucumber_perception/cucumber_depth_node.py` |
| Grasp attach to `GradeResult` | `cucumber_perception/cucumber_analysis_node.py` |
| Scan latch (`/cucumber/scan_enable`) | `cucumber_seg_node.py`, `cucumber_analysis_node.py` |
| MoveIt IK interface (`plan_to_pose`) | **new** `cucumber_control/moveit_interface.py` |
| Sort FSM | **new** `cucumber_control/sort_controller.py` |
| IK smoke entry | **new** `cucumber_control/moveit_smoke.py` |
| Pure pose math + safety gate | **new** `cucumber_control/pose_utils.py` |
| Launch wiring | `cucumber_bringup/launch/module1_only.launch.py` (`with_sort`), **new** `cucumber_control/launch/sort_demo.launch.py` |

New package **`cucumber_control`** lives in `ros2_ws` (not `agrobot_scene`) so it
can depend on `cucumber_msgs` in the same workspace — no cross-workspace build
dependency (WEEK_3_PLAN §4, Option A). `agrobot_scene/pick_place.py` stays as the
arm-only demo; its motion logic was generalised (not copied verbatim) into
`moveit_interface`.

## 2. TF back-projection (`cucumber_depth_node`)

Camera-optical point is now TF-transformed into the arm frame:

```
camera_color_optical_frame → base_link   (camera_link is a fixed child of link_5,
                                          driver publishes camera_link→optical)
```

- New params: `target_frame` (`base_link`), `tf_timeout_s` (0.1),
  `fallback_to_camera_frame` (true).
- `_resolve_point()` looks up the transform at the detection stamp, retries at
  the **latest** time on `Lookup/Connectivity/Extrapolation`, then falls back to
  the camera frame so a stale stamp still publishes (logged once).
- `Depth3DResult.header.frame_id` is now `base_link` (matching its docs); the
  camera-frame branch is the fallback.
- Mask/centroid/depth math unchanged (no accuracy drift).

## 3. Grasp attach (`cucumber_analysis_node`)

- Subscribes `/cucumber/depth_result`; caches the freshest 3D point.
- `_publish_grade` fills `GradeResult.pick_xyz` + `pick_angle_rad` from that
  cache when fresh (`grasp_max_age_s`, default 0.5 s).
- If no fresh/valid point ⇒ zeros **and** appends the `no_grasp` flag.
- `_fresh_grasp()` also rejects an all-zero (unresolved/fallback-failure) point.

## 4. Scan latch (`/cucumber/scan_enable`, `std_msgs/Bool`)

`sort_controller` publishes `false` during SORTING so YOLO idles and the same
cucumber is not re-graded.

- `cucumber_seg_node` subscribes and skips inference/publishing while disabled.
- `cucumber_analysis_node` mirrors it and, on disable, drops settle/latch state
  so the next cucumber starts clean.

## 5. `moveit_interface.plan_to_pose`

- Plans the `arm_group` to a `PoseStamped` via **`PositionConstraint`**
  (sphere region, `pos_tol`) + **`OrientationConstraint`** (`ang_tol`, toggleable)
  on the TCP — no `JointConstraint` for pick/grasp.
- Also: `plan_to_joints`/`arm_to` (named poses for scanning/rest), `gripper(state)`
  + `gripper_to(positions)` via JTC, `publish_scene()` (table + 3 bins) and
  `allow_table_collisions()` (ACM), all ported from `pick_place`.
- `moveit_smoke` plans to an arbitrary `base_link` xyz for IK verification:
  `ros2 run cucumber_control moveit_smoke --xyz 0.5 0.0 0.25`.

## 6. `sort_controller` FSM

```
INIT     → wait MoveIt/JTC; arm→scanning; publish scene
SCANNING → scan_enable=true; wait for a valid GradeResult
SORTING  → scan_enable=false; open → pre-grasp → grasp → close →
           lift → above_bin(grade) → open; return to scanning
         → SCANNING
```

Grasp target `(x, y, z + approach/lift)` in `base_link`, yaw =
`pick_angle_rad`, gripper-down orientation (`roll = grasp_roll`). Grade→bin =
`A/B/C → grade_a/grade_b/grade_c` at the `scene_setup.py` coordinates.

**Safety (`pose_utils.actionable_grade`):** motion only when the grade is known,
carries no `no_grasp`, confidence ≥ `confidence_floor` (0.5) and `pick_xyz` is
finite/non-zero. Pick height is clamped to the tray plane ±`tray_z_tol_m`.
Grasp closure is an explicit finger angle (`gripper_close_rad`, default 0.3,
range 0–0.7) — the repo had two meanings of "close" (0.3 grasp in `pick_place`,
0.0 stow in the SRDF), so the grasp value is now tunable and unambiguous.

## 7. Launch

- `module1_only.launch.py`: new `with_sort:=false` (default unchanged) plus
  `sort_*` args; launches `sort_controller` on a 10 s timer (after move_group).
  The controller holds the `scanning` pose — the same pose `arm_home` uses — so
  there is no competing pose and no override needed.
- `cucumber_control/launch/sort_demo.launch.py`: standalone (MoveIt already up).
- `run_module1.sh`: stale-process list now also clears `sort_controller` /
  `moveit_smoke`.

## 8. Verified

- `py_compile` clean on all touched files; `flake8 --max-line-length=100` clean
  (caught a missing `ActionClient` import pre-run).
- `colcon build` passes: `cucumber_msgs`, `cucumber_control`, `cucumber_perception`,
  `cucumber_bringup`.
- `pytest`: **13** perception tests (6 stability + 4 grasp-attach + 3 TF) and
  **7** `cucumber_control` tests (pose math + safety gate) pass.
- `ros2 pkg executables cucumber_control` → `sort_controller`, `moveit_smoke`.
- `ros2 launch ... --show-args` lists `with_sort` / `sort_*` (module1_only) and
  the sort args (sort_demo).
- `SortController` constructs with all params resolved (ActionClients built).

## 9. Performance / no-accuracy notes

- No change to `analyze_mask()` / `grade_cucumber()` / `analyze_defects()`
  scoring; the depth/TF work is arithmetic on the existing point.
- Scan latch **reduces** GPU work during sorts (YOLO idles); viewer/IO defaults
  in `cucumber_depth_node` remain off in the launch path.
- The grasp attach adds one small message subscription; the freshness check is
  O(1).

## 10. Not yet verified / next

- Live TF: `ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame`
  (confirms the URDF `camera_link` matches the driver's).
- `moveit_smoke` reaching an arbitrary reachable xyz against a live `move_group`.
- End-to-end: camera → settle → grade (`pick_xyz` non-zero) → IK sort to the
  correct bin in RViz; two consecutive cycles.
- If KDL IK fails/flips on grasp poses: raise `ang_tol_rad`, try
  `constrain_orientation:=false`, or add TRAC-IK (`kinematics.yaml`).

## 11. Camera fix — device rejects 15 fps

`run_module1.sh` was stuck in `checkConnectTimer: device not connected` while
`ros2 launch orbbec_camera gemini.launch.xml` worked. Root cause: the Week 2
"camera 15 fps" optimization — this device (SV1301S_U3, structured light) has
**no 15 fps profile**, so the driver logged:

```
stream color is enabled - ... fps: 15 ...
[ERROR] Failed to get profile: Invalid input, No matched video stream profile found!
[ERROR] startDevice failed: ...
```

then entered the reconnect loop (and spun at ~98% CPU). Fix: `camera.launch.py`
defaults `color_fps`/`depth_fps` back to **30** (matching stock
`gemini.launch.xml`), added `color_format`/`depth_format` passthrough, and
`module1_only.launch.py` now forwards `color_fps`/`depth_fps`. Verified:
wrapper connects, `depth_registration:=true` still works, colour/depth ≈30 Hz,
topics `/camera/{color,depth}/{image_raw,camera_info}` present. Also killed stale
`orbbec_camera_node` processes (they hold the device and spin on reconnect).
