#!/usr/bin/env bash
# Source after workspace setup. Use the same ROS_DOMAIN_ID on both hosts.
_ws="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
export ROS_LOCALHOST_ONLY=0
export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
if ! ros2 pkg prefix rmw_cyclonedds_cpp >/dev/null 2>&1; then
  echo "Install ros-humble-rmw-cyclonedds-cpp on both machines." >&2
  return 1
fi
if [[ -z "${CYCLONEDDS_URI:-}" ]]; then
  for _role in robot laptop; do
    _cfg="$_ws/config/cyclonedds_ethernet_${_role}.xml"
    _addr=$(sed -n 's/.*NetworkInterface address="\([^"]*\)".*/\1/p' "$_cfg")
    if ip -4 -o addr show | grep -Fq " $_addr/"; then
      export CYCLONEDDS_URI="file://$_cfg"
      break
    fi
  done
fi
if [[ -z "${CYCLONEDDS_URI:-}" ]]; then
  echo "No 192.168.50.10 or .20 link found. Set CYCLONEDDS_URI for a custom network." >&2
  return 1
fi
echo "[network] domain=$ROS_DOMAIN_ID DDS=$CYCLONEDDS_URI"
unset _ws _role _cfg _addr
