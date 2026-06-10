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
