# AgroBot — Run Guide

Three ways to run the arm motion demo:

1. **RViz only** (no physics) — fastest, lightest, no Gazebo
2. **Gazebo + RViz** — physics simulation with controllers driving the arm
3. **Gazebo (description only)** — load the arm into Gazebo with real-looking meshes, no MoveIt / controllers (useful for checking the model in sim)

Open one terminal per command. **Source the workspace in every terminal** before running any `ros2` command:

```bash
cd ~/FYP_Cucumber/Module_2/agrobot_sim_ws
source install/setup.bash
```

> **Real joints.** Options 1–3 below run the arm in simulation. To drive the
> physical bus servos, see **Option 4** at the end (or `Module_2/README.md` §3b):
> `run_module1.sh hardware:=true`, which starts `ros_robot_controller` + the
> `agrobot_scene robot_hw` bridge that mirrors `/joint_states` onto the servos.

---

## Option 1 — RViz + MoveIt only (no Gazebo)

**Terminal 1** — launch MoveIt and RViz:

```bash
ros2 launch agrobot_moveit_config demo.launch.py
```

Wait until RViz opens with the robot arm.

**Terminal 2** — load the scene (table, bins):

```bash
ros2 run agrobot_scene scene_setup
```

**Terminal 2** — run the full motion sequence:

```bash
ros2 run agrobot_scene pick_place --bin a   # or --bin b / --bin c
```

The arm in RViz executes:
`grading → pick → close gripper → sort_to_bin_X → open gripper → grading`

---

## Option 2 — Gazebo + MoveIt + RViz

**Terminal 1** — launch everything (Gazebo, controllers, MoveIt, RViz):

```bash
ros2 launch agrobot_moveit_config gazebo.launch.py
```

Wait until you see:
- Gazebo window with table + bins
- The arm spawned on the table (cylindrical / boxy looking — simplified visuals for Gazebo)
- RViz with the MotionPlanning panel
- Terminal prints `Successfully loaded controller arm_group_controller`

**Terminal 2** — sync scene objects into MoveIt's planning scene:

```bash
ros2 run agrobot_scene scene_setup
```

**Terminal 2** — run the motion sequence (executes in Gazebo physics):

```bash
ros2 run agrobot_scene pick_place --bin a   # or --bin b / --bin c
```

---

## Option 3 — Gazebo (agrobot_description only)

Loads the arm into Gazebo with the original CAD meshes (decimated for sim) and a fixed base anchored to the world. No MoveIt, no controllers — purely for verifying the URDF / mesh / collision setup.

**Terminal 1**:

```bash
ros2 launch agrobot_description gazebo.launch.py
```

What this launches:
- `gazebo` with `agrobot.world` (same scene as the MoveIt launch: table + 3 bins at the positions defined in `scene_setup.py`)
- `robot_state_publisher` with the original URDF (for TF)
- `spawn_entity.py` with `final_arm_gazebo.urdf` (visual = decimated original meshes, collision = convex hulls). The launch injects a `world → base_link` fixed joint at z=0.75 so the arm sits on the table top.

If you re-export meshes from CAD or edit `final_arm.urdf`, regenerate the Gazebo assets:

```bash
cd src/agrobot_description
python3 scripts/make_collision_meshes.py   # rebuild meshes/collision/*.STL
python3 scripts/make_visual_meshes.py      # rebuild meshes/gazebo_visual/*.STL
python3 scripts/make_gazebo_urdf.py        # regenerate final_arm_gazebo.urdf
cd ../.. && colcon build --packages-select agrobot_description
```

---

## Option 4 — Real hardware (real joints)

Drives the physical bus servos. The MoveIt stack still runs on mock hardware,
so executing a plan updates `/joint_states`; the `agrobot_scene robot_hw` bridge
converts those angles to servo pulses and publishes them to
`ros_robot_controller` (serial board at `/dev/stm32`, 1 Mbaud).

```
MoveIt -> arm_group_controller (mock) -> /joint_states
       -> robot_hw -> /ros_robot_controller/bus_servo/set_state
       -> ros_robot_controller (serial) -> bus servos
```

**Terminal 1** — build once, then launch with hardware enabled:

```bash
cd ~/FYP_Cucumber/Module_2/agrobot_sim_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install

cd ../ros2_ws
source /opt/ros/humble/setup.bash
HARDWARE_WS=/home/robotic/workspaces/cocoabot_ws ./run_module1.sh hardware:=true
```

`HARDWARE_WS` must provide `ros_robot_controller` + `ros_robot_controller_msgs`
(the cocoabot / arduino workspace). On start the arm moves to `scanning` with the
gripper `partial_open`; on Ctrl-C it closes the gripper and returns to `rest`.

**Check it is bridging** (Terminal 2):

```bash
source /opt/ros/humble/setup.bash
source ~/FYP_Cucumber/Module_2/agrobot_sim_ws/install/setup.bash
ros2 topic hz /joint_states                                    # MoveIt drives this
ros2 topic echo /ros_robot_controller/bus_servo/set_state --once
```

Servo mapping: `joint_1→1`, `joint_2→2/3`, `joint_3→4/5`, `joint_4→6`,
`joint_5→7`, `right_gripper_joint→8`, `right_cutter_joint→9`.

> **Safety:** only run with the arm clear of obstacles. `robot_hw` commands
> nothing until MoveIt publishes a `/joint_states` update. If a joint moves the
> wrong way, stop and tune the pulse mapping in `robot_hw.py` before continuing.

---

## Cleanup between runs

If Gazebo gets stuck or you need a clean slate:

```bash
pkill -9 -x gzserver
pkill -9 -x gzclient
pkill -9 -f move_group
pkill -9 -f rviz2
```

Then relaunch.

---

## Adding/changing named poses

Named poses live in `src/agrobot_moveit_config/config/agrobot.srdf` as `<group_state>` blocks.

To capture a new pose:

1. In RViz → MotionPlanning panel → **Joints** tab — drag the joint sliders to the pose you want.
2. Read off the angles (degrees) from the slider labels.
3. Convert to radians: `degrees × π/180`.
4. Add a new `<group_state name="my_pose" group="arm_group">` block in the SRDF.
5. Also add the same joint values to `pick_place.py` → `ARM_POSES` dict if you want the script to use it.
6. Rebuild:

```bash
colcon build --packages-select agrobot_moveit_config
```

---

## Files at a glance

| File | Purpose |
|---|---|
| `agrobot_moveit_config/config/agrobot.srdf` | Named joint poses (`rest`, `grading`, `pick`, `sort_to_bin_a/b/c`) |
| `agrobot_scene/agrobot_scene/scene_setup.py` | Table, bins positions (MoveIt planning scene) |
| `agrobot_scene/agrobot_scene/pick_place.py` | Arm motion cycle script |
| `agrobot_description/urdf/final_arm.urdf` | Original arm (used by RViz/MoveIt) |
| `agrobot_description/urdf/final_arm_gazebo.urdf` | Auto-generated; decimated visual meshes + convex-hull collisions. Used by both Gazebo launches. Regenerate with `scripts/make_gazebo_urdf.py` — do not edit by hand |
| `agrobot_description/meshes/*.STL` | Original CAD meshes (RViz/MoveIt) — do not modify |
| `agrobot_description/meshes/gazebo_visual/*.STL` | Decimated visual meshes for Gazebo (~5 MB total, was 28 MB) |
| `agrobot_description/meshes/collision/*.STL` | Convex-hull collision meshes for Gazebo (~316 KB total) |
| `agrobot_description/scripts/make_collision_meshes.py` | Build convex hulls from original STLs (scipy `ConvexHull`) |
| `agrobot_description/scripts/make_visual_meshes.py` | Build decimated visuals via numpy vertex clustering |
| `agrobot_description/scripts/make_gazebo_urdf.py` | Generate `final_arm_gazebo.urdf` from `final_arm.urdf` |
| `agrobot_description/worlds/agrobot.world` | Gazebo world (table + bins, matches `scene_setup.py`) |
