#!/usr/bin/env bash
set -e
cd "$(dirname "${BASH_SOURCE[0]}")/.."
source /opt/ros/humble/setup.bash
source install/setup.bash
source scripts/ros_network_env.sh
if [[ -n "${CUCUMBER_DEVICE:-}" ]]; then set -- "device:=$CUCUMBER_DEVICE" "$@"; fi
exec ros2 launch cucumber_perception perception.launch.py \
  color_topic:=/cucumber/inference/image_raw process_rate_hz:=15.0 \
  "$@" run_depth:=false split_mode:=true \
  run_seg:=true run_analysis:=true publish_vis:=false publish_grade_images:=true
