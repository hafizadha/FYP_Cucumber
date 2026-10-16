#!/usr/bin/env bash
# AgroBot vision + arm bringup (camera + perception + cocoabot arm + sort loop).
#
# Workspaces sourced:
#   /opt/ros/humble
#   ORBBEC_WS   (default /home/robotic/workspaces/ros2_ws)  -> orbbec_camera
#   HARDWARE_WS (default /home/robotic/workspaces/cocoabot_ws) -> cocoabot_moveit_config,
#               ros_robot_controller(_msgs)
#   this workspace (Module_2/ros2_ws) -> cucumber_perception / _control / _bringup
#
# Examples:
#   ./run_module1.sh                          # vision + arm bringup (mock, no servos)
#   ./run_module1.sh hardware:=true           # drive the real bus servos
#   ./run_module1.sh with_arm:=false          # vision only
#   ./run_module1.sh arm_rviz:=true           # open RViz with the arm
#
# Verify in another terminal (once the camera + perception run):
#   cd Module_2/ros2_ws && ./scripts/verify_camera.sh
#   ros2 topic echo /cucumber/grade_result

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ORBBEC_WS="${ORBBEC_WS:-/home/robotic/workspaces/ros2_ws}"
COCOABOT_WS="${HARDWARE_WS:-${COCOABOT_WS:-/home/robotic/workspaces/cocoabot_ws}}"

echo "[run_module1] Killing stale perception/camera/arm processes..."
for pat in cucumber_seg_node cucumber_analysis_node cucumber_depth_node \
           sort_controller moveit_smoke orbbec_camera_node \
           robot_arm_controller ros_robot_controller \
           move_group robot_state_publisher; do
  pkill -9 -f "${pat}" 2>/dev/null || true
done
sleep 1

echo "[run_module1] Sourcing ROS 2 + workspaces..."
source /opt/ros/humble/setup.bash

if [[ -f "${ORBBEC_WS}/install/setup.bash" ]]; then
  source "${ORBBEC_WS}/install/setup.bash"
else
  echo "[run_module1] WARNING: Orbbec workspace not found at ${ORBBEC_WS}; camera may not start."
fi

if [[ -f "${COCOABOT_WS}/install/setup.bash" ]]; then
  source "${COCOABOT_WS}/install/setup.bash"
else
  echo "[run_module1] WARNING: cocoabot workspace not found at ${COCOABOT_WS}; arm will be skipped."
fi

source "${WS_DIR}/install/setup.bash"

echo "[run_module1] Launching cucumber_bringup/module1_only.launch.py..."
exec ros2 launch cucumber_bringup module1_only.launch.py "$@"
