#!/usr/bin/env bash
# Run the simplified cucumber demo (all joints hardcoded, no MoveIt IK/collision).
#
#   ./run_demo.sh
#   ORBBEC_WS=/path/to/orbbec ./run_demo.sh
#   COCOABOT_WS=/path/to/cocoabot_ws ./run_demo.sh
#   ./run_demo.sh confidence_floor:=0.5
#
# Robot side only: camera + depth + arm/control + hardware. Perception (YOLO
# seg + analysis) and the dashboard run on the laptop. Start
# scripts/run_laptop_perception.sh there before the robot can become READY.

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -z "${COCOABOT_WS:-}" ]]; then
  for candidate in \
      "${WS_DIR}/../../../CocoaBot/cocoabot_ws" \
      "/home/robotic/workspaces/cocoabot_ws"; do
    if [[ -f "${candidate}/install/setup.bash" ]]; then
      COCOABOT_WS="${candidate}"
      break
    fi
  done
fi

ARGS=("$@")

echo "[run_demo] Killing stale robot-side processes..."
for pat in demo_controller sort_controller arm_home \
           color_forward_node system_ready \
           cucumber_seg_node cucumber_analysis_node cucumber_depth_node \
           orbbec_camera_node robot_arm_controller \
           ros_robot_controller ros2_control_node robot_state_publisher \
           move_group; do
  pkill -9 -f "${pat}" 2>/dev/null || true
done
sleep 1

echo "[run_demo] Sourcing ROS 2 + workspaces..."
source /opt/ros/humble/setup.bash
if [[ -n "${ORBBEC_WS:-}" ]] && [[ -f "${ORBBEC_WS}/install/setup.bash" ]]; then
  source "${ORBBEC_WS}/install/setup.bash"
fi
if [[ -n "${COCOABOT_WS:-}" ]] && [[ -f "${COCOABOT_WS}/install/setup.bash" ]]; then
  source "${COCOABOT_WS}/install/setup.bash"
else
  echo "[run_demo] WARNING: cocoabot_ws not found; arm will be skipped."
fi
source "${WS_DIR}/install/setup.bash"

# shellcheck source=scripts/ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

# move_group is headless-safe (MoveIt 3D sensors are disabled in
# cucumber_bringup/cocoabot_arm.launch.py); RViz still needs a real DISPLAY.

echo "[run_demo] Launching cucumber_bringup/demo.launch.py..."
ros2 launch cucumber_bringup demo.launch.py "${ARGS[@]}"
