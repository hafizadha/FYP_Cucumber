# Cucumber Grading & Sorting — How to Run

End-to-end cucumber grading/sorting stack: Orbbec camera + YOLOv11 perception
(`ros2_ws`) and the physical arm (`cocoabot_ws`, read-only dependency).
Tested on **ROS 2 Humble**.

> Detailed guides: `ros2_ws/README.md` (camera + perception).

---

## 1. Prerequisites (one-time)

- ROS 2 Humble: `source /opt/ros/humble/setup.bash`
- Orbbec driver workspace built (provides `orbbec_camera`), e.g.
  `/home/robotic/workspaces/ros2_ws/install`
- `cocoabot_ws` built and sourced (provides `cocoabot_moveit_config`,
  `ros_robot_controller`, `ros_robot_controller_msgs`). It is **read-only** —
  this project only sources it, never modifies it.
  - laptop: `/home/hafizadha/FYP/CocoaBot/cocoabot_ws`
  - robot: `/home/robotic/workspaces/cocoabot_ws`
- System Python deps: `rclpy`, `cv_bridge`, `opencv-python`, `numpy`, `torch`,
  `ultralytics`
- Module 1 weights: `models/cuke_seg.pt`

## 2. Build

Only `ros2_ws` is built here (`cocoabot_ws` is prebuilt and read-only):

```bash
cd Module_2/ros2_ws && source /opt/ros/humble/setup.bash && colcon build --symlink-install
```

## 3. Run the full robot (camera + perception + arm)

```bash
cd Module_2/ros2_ws
ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh
```

`run_module1.sh` sources ROS + the Orbbec workspace + `cocoabot_ws` and launches
`module1_only.launch.py`, which:

- starts the camera + `cucumber_perception`, and the arm MoveIt stack
  (`cocoabot_moveit_config`);
- moves the arm to the **`scanning`** pose (`joint_1..5 = 0, 62, -69, -65, 0`°)
  and sets the gripper to **`partial_open`**;
- on **Ctrl-C / shutdown**, closes the gripper and returns the arm to **`rest`**.

Common overrides:

```bash
./run_module1.sh with_arm:=false                 # vision only
./run_module1.sh arm_rviz:=false                 # skip RViz
./run_module1.sh camera_name:=camera conf:=0.6   # tune perception
./run_module1.sh arm_start_pose:=scanning arm_start_gripper:=open
```

## 3b. Run on the real robot (real joints)

Same stack, but `hardware:=true` also drives the physical bus servos. The
MoveIt stack stays on mock hardware; its commanded `joint_states` are mirrored
onto the arm by cocoabot's `robot_arm_controller` → `ros_robot_controller`.

```bash
cd Module_2/ros2_ws
COCOABOT_WS=/home/robotic/workspaces/cocoabot_ws \
  ./run_module1.sh hardware:=true
```

- `COCOABOT_WS` must contain `cocoabot_moveit_config`, `ros_robot_controller` +
  `ros_robot_controller_msgs`; `run_module1.sh` auto-detects it on laptop/robot.
- On start the arm moves to `scanning` with the gripper `partial_open`; on
  Ctrl-C it closes the gripper and returns to `rest`.
- The servo board is on `/dev/stm32` (baud 1 000 000); the udev rule
  `99-ttyACM0.rules` handles the STM32 link.

## 3c. Run the sort loop (Week 3, grade → sort)

> **A grade alone does not move the arm.** The arm moves only when
> `sort_controller` is running — i.e. launch with **`with_sort:=true`** (default
> is `false`). Without it, `/cucumber/grade_result` is published but nothing
> consumes it, so the robot just sits at the **`scanning`** pose.

Adds `sort_controller` (consumes `/cucumber/grade_result.pick_xyz`, uses MoveIt
IK only to grasp the cucumber, then moves to the hardcoded
`sort_to_bin_<grade>` joint pose to drop it):

```bash
cd Module_2/ros2_ws
ORBBEC_WS=/home/robotic/workspaces/ros2_ws \
  ./run_module1.sh with_sort:=true
```

`run_module1.sh` prints `SORT ENABLED`. The arm holds the **`scanning`** pose
(the same startup pose `arm_home` uses to point the camera at the tray) while it
waits for a cucumber. If a grade is ignored, `sort_controller` logs the reason
(`no_grasp`, `low_confidence`, `invalid_pick`, ...).

- `with_sort:=true` launches `cucumber_control/sort_controller` after move_group.
- Standalone alternative (MoveIt + perception already up):
  `ros2 launch cucumber_control sort_demo.launch.py`.

Details: `WEEK_3_LOG.md`.

## 4. Run the arm alone (no camera)

```bash
source /home/robotic/workspaces/cocoabot_ws/install/setup.bash
ros2 launch cocoabot_moveit_config demo.launch.py    # RViz + MoveIt (mock hardware)

# Terminal 2 — home the arm (build/source ros2_ws first)
ros2 run cucumber_control arm_home --ros-args -p start_pose:=scanning
```

## 5. Verify

```bash
cd Module_2/ros2_ws && ./scripts/verify_camera.sh    # topics, rates, TF
ros2 topic echo /cucumber/detections --once           # one detection
ros2 run tf2_ros tf2_echo base_link camera_color_optical_frame   # Week 3 TF
ros2 topic echo /cucumber/depth_result                # base_link XYZ (pick point)
ros2 topic echo /cucumber/grade_result                # grade + pick_xyz + pick_angle_rad
ros2 topic echo /cucumber/scan_enable                 # false during SORTING
ros2 run rqt_image_view rqt_image_view                # pick /cucumber/vis_frame
```

Success = a live single-instance detection on `/cucumber/detections`, a grade on
`/cucumber/grade_result` once the cucumber has been still for ~5 frames, and the
annotated frame on `/cucumber/vis_frame`, with the arm at the scanning pose.

## 6. Troubleshooting

- **`orbbec_camera` not found** — source the Orbbec workspace or set `ORBBEC_WS`.
- **No detections** — check `/camera/color/image_raw` is streaming and lower `conf`.
- **`checkConnectTimer: device not connected` loop** — the driver could not open a
  stream profile. This device only exposes a **30 fps** profile, so do **not** set
  `color_fps`/`depth_fps` to 15 (the SDK fails `No matched video stream profile
  found` → `startDevice failed`). Keep the default 30, or pass
  `color_fps:=30 depth_fps:=30`. Also check the USB link (a bad cable / USB-2 hub
  shows `Cannot enable. Maybe the USB cable is bad?` in `dmesg`).
- **Arm skipped** — source `cocoabot_ws`, or use `with_arm:=false` for vision only.
- **MoveIt/RViz stuck between runs** — `pkill -9 -f "move_group|rviz2|robot_arm_controller|arm_home"` and relaunch.
