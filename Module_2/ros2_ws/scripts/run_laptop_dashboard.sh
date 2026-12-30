#!/usr/bin/env bash
set -e
cd "$(dirname "${BASH_SOURCE[0]}")/.."
export FYP_ROOT="$(cd ../.. && pwd)"
source /opt/ros/humble/setup.bash
source install/setup.bash
source scripts/ros_network_env.sh
exec ros2 run cucumber_telemetry dashboard_bridge --ros-args \
  --params-file src/cucumber_telemetry/config/telemetry.yaml \
  -p live_frame_topic:=/cucumber/inference/image_raw -p bind_host:=127.0.0.1 "$@"
