#!/usr/bin/env bash
# Module 1 vision bringup: Orbbec camera + cucumber_perception + AgroBot arm.
#
# The Orbbec driver lives in a separate workspace. Point ORBBEC_WS at it if it
# is not already on your environment, e.g.:
#   ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh
#
# The AgroBot arm (MoveIt) lives in Module_2/agrobot_sim_ws. It is sourced
# automatically (override with AGROBOT_WS=...). If it cannot be found the arm is
# skipped and vision still runs (pass with_arm:=false to skip it explicitly).
#
# Real hardware: pass hardware:=true. This also needs ros_robot_controller +
# ros_robot_controller_msgs; point HARDWARE_WS at that workspace (e.g. the
# cocoabot workspace) so it is sourced automatically:
#   HARDWARE_WS=/home/robotic/workspaces/cocoabot_ws ./run_module1.sh hardware:=true
#
# Then verify in another terminal:
#   ./scripts/verify_camera.sh
#   ros2 run cucumber_perception cucumber_seg_node --ros-args -p color_topic:=/camera/color/image_raw

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGROBOT_WS="${AGROBOT_WS:-${WS_DIR}/../agrobot_sim_ws}"

echo "[run_module1] Killing stale perception/camera processes..."
pkill -9 -f cucumber_seg_node 2>/dev/null || true
pkill -9 -f orbbec_camera_node 2>/dev/null || true
sleep 1

echo "[run_module1] Sourcing ROS 2 + workspaces..."
source /opt/ros/humble/setup.bash
if [[ -n "${ORBBEC_WS:-}" ]]; then
  if [[ -f "${ORBBEC_WS}/install/setup.bash" ]]; then
    source "${ORBBEC_WS}/install/setup.bash"
  elif [[ -f "${ORBBEC_WS}/setup.bash" ]]; then
    source "${ORBBEC_WS}/setup.bash"
  fi
fi
if [[ -f "${AGROBOT_WS}/install/setup.bash" ]]; then
  source "${AGROBOT_WS}/install/setup.bash"
else
  echo "[run_module1] WARNING: AgroBot workspace not found at ${AGROBOT_WS}; arm will be skipped."
fi
if [[ -n "${HARDWARE_WS:-}" ]]; then
  if [[ -f "${HARDWARE_WS}/install/setup.bash" ]]; then
    source "${HARDWARE_WS}/install/setup.bash"
  elif [[ -f "${HARDWARE_WS}/setup.bash" ]]; then
    source "${HARDWARE_WS}/setup.bash"
  else
    echo "[run_module1] WARNING: HARDWARE_WS set but no setup.bash found at ${HARDWARE_WS}."
  fi
fi
source "${WS_DIR}/install/setup.bash"

echo "[run_module1] Launching cucumber_bringup/module1_only.launch.py..."
exec ros2 launch cucumber_bringup module1_only.launch.py "$@"
