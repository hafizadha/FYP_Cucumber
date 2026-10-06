# Module 2 — Week 2 Log

**Date:** 2026-10-06 · **Focus:** arm start/stop poses, gripper states, real-joint bringup · **Status:** done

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
  `Module_2/WEEK_2_LOG.md`.
- **Changed:** `agrobot_scene/{setup.py,package.xml}` (`robot_hw` entry point +
  hardware deps), `arm_home.py` (gripper), `pick_place.py` (gripper presets),
  `agrobot.srdf` (`partial_open`), `module1_only.launch.py` (`hardware` arg),
  `run_module1.sh` (`HARDWARE_WS`), `RUN_GUIDE.md`.

## 6. Verified

- `py_compile` + SRDF XML parse pass; `colcon build` of `agrobot_scene` and
  `cucumber_bringup` succeeds.
- `ros2 launch ... --show-args` lists `hardware`, `arm_start_gripper`,
  `arm_stop_gripper`, `robot_hw_duration`.
- `robot_hw` starts and resolves `ros_robot_controller_msgs`.
- Real hardware was **not** actuated during development (reference read-only).

## 7. Assumptions / open items

- Assumes the physical arm matches the cocoabot servo layout (IDs 1–9, pulse
  ranges). Verified only against the reference code, not on hardware yet.
- `left_gripper_joint` has no servo (mimic) — only `right_gripper_joint` is driven.
- Stability gate → curvature/colour/defects → `assign_grade()` (PLAN.md Week 2 CV
  scope) still pending.

## 8. Next

- First powered test: confirm `scanning`/`rest` directions, then tune pulse
  offsets / directions if a joint is mirrored.
- Continue PLAN.md Week 2 CV scope: stability gate → analysis → grade.
