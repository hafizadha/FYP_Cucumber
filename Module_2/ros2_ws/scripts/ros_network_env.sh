#!/usr/bin/env bash
# Pin ROS 2 DDS to the wired 192.168.50.0/24 link.
#
# CycloneDDS otherwise autoselects the interface used by the default route
# (usually WiFi), so ROS discovery never reaches the laptop over Ethernet even
# though SSH and ping work. This helper selects the matching per-machine config
# and forces the RMW used by both machines.
#
# Source this from a bash run script after every workspace setup.bash has been
# sourced and before the ROS launch, so it has the final say:
#   source "${WS_DIR}/scripts/ros_network_env.sh"

_ros_network_ws="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

if ip -4 -o addr show 2>/dev/null | grep -q '192\.168\.50\.10/'; then
  _ros_network_cfg="${_ros_network_ws}/config/cyclonedds_ethernet_robot.xml"
elif ip -4 -o addr show 2>/dev/null | grep -q '192\.168\.50\.20/'; then
  _ros_network_cfg="${_ros_network_ws}/config/cyclonedds_ethernet_laptop.xml"
else
  _ros_network_cfg=""
fi

if [[ -n "${_ros_network_cfg}" && -f "${_ros_network_cfg}" ]]; then
  export CYCLONEDDS_URI="file://${_ros_network_cfg}"
  echo "[ros_network] CycloneDDS pinned to wired link: ${CYCLONEDDS_URI}"
else
  echo "[ros_network] WARNING: no 192.168.50.10/24 or 192.168.50.20/24 address found;" \
       "leaving CycloneDDS interface selection to autodetect." >&2
fi

export RMW_IMPLEMENTATION="rmw_cyclonedds_cpp"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
export ROS_LOCALHOST_ONLY=0

if ! ros2 pkg prefix rmw_cyclonedds_cpp >/dev/null 2>&1; then
  echo "[ros_network] ERROR: rmw_cyclonedds_cpp is not installed;" \
       "run: sudo apt install ros-humble-rmw-cyclonedds-cpp" >&2
fi

unset _ros_network_ws _ros_network_cfg
