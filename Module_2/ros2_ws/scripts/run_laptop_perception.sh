#!/usr/bin/env bash
# Laptop side: YOLO seg + grading analysis. The robot runs everything else.
#
#   ./scripts/run_laptop_perception.sh
#   ./scripts/run_laptop_perception.sh color_topic:=/camera/color/image_raw
#   CUCUMBER_DEVICE=cpu ./scripts/run_laptop_perception.sh
# Stop an old launch with Ctrl+C before starting another.
#
# The dashboard is separate; run it yourself on this laptop with:
#   ros2 run cucumber_telemetry dashboard_bridge --ros-args \
#     -p live_frame_topic:=/cucumber/inference/image_raw -p public_host:=127.0.0.1
#
# Use the raw forwarded colour stream for the live feed, not /cucumber/vis_frame:
# the annotated preview is produced by YOLO and stalls when inference is slow.
#
# ORBBEC_WS and COCOABOT_WS are robot-only and are NOT sourced here.

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"

# shellcheck source=ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

echo "[laptop] ROS_DOMAIN_ID=${ROS_DOMAIN_ID:-0} RMW=${RMW_IMPLEMENTATION:-default} CYCLONEDDS_URI=${CYCLONEDDS_URI:-unset}"

_device_args=()
if [[ -n "${CUCUMBER_DEVICE:-}" ]]; then
  _device_args=("device:=${CUCUMBER_DEVICE}")
fi

exec ros2 launch cucumber_perception perception.launch.py \
  color_topic:=/cucumber/inference/image_raw \
  run_seg:=true \
  run_analysis:=true \
  run_depth:=false \
  publish_vis:=true \
  "${_device_args[@]}" \
  vis_rate_hz:=5.0 \
  defect_model_idle_unload_s:=0.0 \
  process_rate_hz:=15.0 \
  save_output_images:=true \
  "$@"
