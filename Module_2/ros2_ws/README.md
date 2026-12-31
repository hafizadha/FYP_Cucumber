# Module 2 ROS 2 run guide

## Build and fix `Package 'cucumber_control' not found`

Run these commands in **Bash** from `FYP_Cucumber/Module_2/ros2_ws`. If your terminal uses another shell, start Bash with `bash` first. This checkout needs its own build, including after the controller executable was renamed to `sort_controller`.

```bash
source /opt/ros/humble/setup.bash

# Source these before building or running if they are in separate workspaces.
# Replace the paths with the actual paths on your machine.
# source /path/to/orbbec_ws/install/setup.bash
# source /path/to/cocoabot_ws/install/setup.bash

colcon list
colcon build --symlink-install
source install/setup.bash
export FYP_ROOT="$(cd ../.. && pwd)"

ros2 pkg prefix cucumber_control
ros2 pkg executables cucumber_control
```

The executable list should show `sort_controller` and `system_ready`. If only the controller needs rebuilding, use `colcon build --symlink-install --packages-up-to cucumber_control`. Check that the build finishes successfully before sourcing it. In **every new terminal**, repeat the source commands and the `FYP_ROOT` export from the same workspace directory. For the camera and arm, verify package discovery with `ros2 pkg prefix orbbec_camera` and `ros2 pkg prefix cocoabot_moveit_config`, respectively.

Keep the full repository on the machine running the nodes. Perception uses `Module_1/scripts` and the weights in `models/`. For the dashboard frontend and Python dependencies, see the [dashboard README](../../cucumber-dashboard/README.md).

## Run the nodes separately

Run each command in a separate terminal after sourcing the workspace. Start the camera first, then segmentation, depth, and analysis. Choose either the individual commands or a launch file that starts those same nodes to avoid duplicates.

### Camera

```bash
ros2 launch cucumber_bringup camera.launch.py depth_registration:=true
```

This starts the Orbbec driver and publishes colour, camera intrinsics, and depth aligned to the colour image. It requires the external `orbbec_camera` package.

### `cucumber_seg_node`

```bash
ros2 run cucumber_perception cucumber_seg_node --ros-args \
  --params-file src/cucumber_perception/config/perception.yaml
```

Reads `/camera/color/image_raw` and publishes the cucumber ROI and mask on `/cucumber/detections`. To feed the dashboard a live annotated preview, append `-p publish_vis:=true` to this command.

### `cucumber_depth_node`

```bash
ros2 run cucumber_perception cucumber_depth_node --ros-args \
  --params-file src/cucumber_perception/config/perception.yaml
```

Reads detections, `/camera/depth/image_raw`, and `/camera/color/camera_info`. Publishes `/cucumber/depth_result`. A pick target for the arm requires a calibrated transform from `camera_color_optical_frame` to `base_link`.

### `cucumber_analysis_node`

```bash
ros2 run cucumber_perception cucumber_analysis_node --ros-args \
  --params-file src/cucumber_perception/config/perception.yaml
```

Uses Module 1 to grade the detected cucumber and publishes `/cucumber/grade_result`. It can publish a grade without a valid 3D pick target.

### `dashboard_bridge`

```bash
ros2 run cucumber_telemetry dashboard_bridge --ros-args \
  --params-file src/cucumber_telemetry/config/telemetry.yaml
```

Saves grading records and serves the HTTP API on port `8000` by default. With the frontend built, open `http://localhost:8000/` on the same machine or use the robot's IP from the laptop. If another local process already uses port 8000, append `-p http_port:=8001` and use that port in the browser.

### `system_ready`

```bash
ros2 run cucumber_control system_ready
```

Checks the camera, perception nodes, and MoveIt arm stack, then publishes `/cucumber/system_ready`. For a vision-only readiness check, append `--ros-args -p require_arm:=false`.

### `sort_controller`

Start the camera, perception nodes, MoveIt arm stack, and `system_ready` first. The controller waits for readiness before homing the arm and starts sorting when it receives a valid grade and pick target. With the physical servo bridge running, this can move the robot.

```bash
ros2 run cucumber_control sort_controller --ros-args \
  --params-file src/cucumber_control/config/demo.yaml
```

The equivalent standalone launch command is `ros2 launch cucumber_control sort_controller.launch.py`.

## Launch files

| What to start | Command |
| --- | --- |
| Orbbec camera with depth registration | `ros2 launch cucumber_bringup camera.launch.py` |
| Lower-level Orbbec driver launch with respawn | `ros2 launch cucumber_bringup orbbec_gemini_respawn.launch.xml depth_registration:=true` |
| All three perception nodes, with the camera already running | `ros2 launch cucumber_perception perception.launch.py` |
| Headless CocoaBot MoveIt and arm controllers | `ros2 launch cucumber_bringup cocoabot_arm.launch.py` |
| Readiness-gated serial driver and physical servo bridge | `ros2 launch cucumber_bringup hardware.launch.py` |
| Sort controller, with the rest of the stack already running | `ros2 launch cucumber_control sort_controller.launch.py` |
| Camera, perception, readiness, and dashboard, with the arm disabled | `ros2 launch cucumber_bringup demo.launch.py with_arm:=false with_sort:=false` |

For the **full physical robot demo**, source the external Orbbec and CocoaBot workspaces, confirm the arm's travel area is clear, and use the wrapper so shutdown returns the arm to its rest pose before stopping MoveIt:

```bash
./run_demo.sh with_arm:=true with_sort:=true hardware:=true
```

Leave out `hardware:=true` to run with mock arm controllers. To start your own sort controller alongside `demo.launch.py`, pass `run_demo_controller:=false` to `demo.launch.py` so it does not start a second controller. That launch argument keeps its original name.

Use `--show-args` to list launch options without starting any nodes:

```bash
ros2 launch cucumber_bringup demo.launch.py --show-args
ros2 launch cucumber_control sort_controller.launch.py --show-args
```

## Check what is running

```bash
ros2 node list
ros2 topic list
ros2 topic info /cucumber/detections
ros2 topic info /cucumber/depth_result
ros2 topic info /cucumber/grade_result
ros2 topic echo /cucumber/system_ready --qos-durability transient_local --once
```

If the controller stays idle, check `/cucumber/system_ready` and the grade result. A grade carrying `no_grasp` gives the controller no usable pick target. Check depth registration and the camera-to-arm TF if the detection and grade are present but the pick target is missing.
