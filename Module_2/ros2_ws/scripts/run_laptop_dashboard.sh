#!/usr/bin/env bash
# Laptop telemetry bridge: consume the configured YOLO preview.
# Start run_laptop_perception.sh to publish /cucumber/vis_frame.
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
  -p public_host:=127.0.0.1 \
  "$@"
