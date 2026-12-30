# Two-machine demo on ROS 2 Humble

Use the same final-submission-v2 source and message definitions on both hosts.
The robot runs the Orbbec camera, colour relay, depth, TF, readiness checks,
MoveIt and the existing demo controller. The laptop runs segmentation,
quality analysis and the dashboard including its SQLite database.
The original ./run_demo.sh still runs the single-machine demo.

## Prepare both machines

Use the wired link with robot 192.168.50.10/24 and laptop 192.168.50.20/24.
Use the same ROS_DOMAIN_ID on both (default 0). The scripts select the
matching CycloneDDS profile. For a different network provide CYCLONEDDS_URI
on both hosts. Allow DDS discovery and data on the wired interface.
From Module_2/ros2_ws on both hosts run

```bash
source /opt/ros/humble/setup.bash
ros2 pkg prefix rmw_cyclonedds_cpp
colcon build --symlink-install
```

If missing, install ros-humble-rmw-cyclonedds-cpp. Use the existing Orbbec
and CocoaBot workspaces on the robot. The split profile expects reliable
colour and registered depth publishers, as provided by the default camera QoS.
The laptop needs the Python dependencies in cucumber-dashboard/server/requirements.txt
and the two weights under models. Build the existing UI once on the laptop
with Node 22 from cucumber-dashboard using `npm ci && npm run build`.

## Start from Module_2/ros2_ws

Stop any older demo first. Start each command in its own terminal.

1. Laptop dashboard — `./scripts/run_laptop_dashboard.sh`
2. Laptop perception — `./scripts/run_laptop_perception.sh`
3. Robot camera test — `ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_robot.sh with_arm:=false`

Open http://127.0.0.1:8000 on the laptop. The bridge serves the API and
built UI itself. Do not launch a second server on port 8000. The default
store is cucumber-dashboard/server/data/cucumber.db on the laptop.
A camera-only check can produce no_grasp and NULL XYZ when base_link TF
is unavailable. The camera relay sends original colour frames at up to 15 Hz.
For a slower link try `forward_color_rate_hz:=8.0` on the robot.
Set CUCUMBER_DEVICE=cpu before the perception command to force CPU inference.

To run the full demo, stop the camera test with Ctrl+C and run
`ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_robot.sh` on the robot.
Pass `sort_scan_pose:=detect` to grade in CocoaBot's forward-facing pose.
The default is `scanning`.
Hardware defaults to false. The existing hardware:=true option enables physical
servo motion. Stop the robot launcher first and wait for controller shutdown
before stopping the laptop processes.

## Check communication

Use `./scripts/ros2_eth.sh node list --no-daemon` on either machine.
Check rates using `./scripts/ros2_eth.sh topic hz /cucumber/inference/image_raw`
on the laptop. During a stable detection, inspect /cucumber/detections on
the robot and /cucumber/depth_result on the laptop. GradeResult returns
on /cucumber/grade_result. Depth images and camera intrinsics stay on the robot.
The scan-enable signal still comes from the robot. If the link goes down,
stop the demo and check both machines before restarting.
