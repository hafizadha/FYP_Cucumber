#!/usr/bin/env bash
# Laptop telemetry bridge: consume the forwarded raw camera image.
#
# Do NOT use /cucumber/vis_frame here. That topic is produced by YOLO inside
# cucumber_seg_node, so the live feed freezes whenever inference is slow or
# scanning is muted. /cucumber/inference/image_raw is the unmodified colour
# stream forwarded by the robot's color_forward_node, independent of inference.
set -e
WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Kill stale bridges first. Multiple dashboard_bridge instances share the same
# SQLite DB and every one of them persists the same GradeResult, which shows up
# as duplicate records (4x per grade) with the same timestamp.
pkill -9 -f "cucumber_telemetry.*dashboard_bridge" 2>/dev/null || true
sleep 0.5

source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"

# shellcheck source=ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

exec ros2 run cucumber_telemetry dashboard_bridge --ros-args \
  --params-file "${WS_DIR}/src/cucumber_telemetry/config/telemetry.yaml" \
  -p live_frame_topic:=/cucumber/inference/image_raw \
  -p public_host:=127.0.0.1 \
  "$@"
