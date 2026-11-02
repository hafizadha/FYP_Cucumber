#!/usr/bin/env bash
# Laptop telemetry bridge: consume the laptop preview, never raw robot video.
set -e
WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"

# shellcheck source=ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

exec ros2 run cucumber_telemetry dashboard_bridge --ros-args \
  --params-file "${WS_DIR}/src/cucumber_telemetry/config/telemetry.yaml" \
  -p live_frame_topic:=/cucumber/vis_frame \
  -p public_host:=127.0.0.1 \
  "$@"
