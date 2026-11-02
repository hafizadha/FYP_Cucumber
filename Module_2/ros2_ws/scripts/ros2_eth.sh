#!/usr/bin/env bash
# Run a ros2 CLI command with the wired-link DDS environment applied.
#
# Use this for ad-hoc commands on either machine, e.g.:
#   ./scripts/ros2_eth.sh daemon stop
#   ./scripts/ros2_eth.sh node list
#   ./scripts/ros2_eth.sh topic hz /cucumber/inference/image_raw
#
# Without this, a fresh ros2 CLI can create its own CycloneDDS participant with
# the default (WiFi) interface and appear "disconnected" even when the graph is
# healthy.

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

source /opt/ros/humble/setup.bash
if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
  source "${WS_DIR}/install/setup.bash"
fi
# shellcheck source=ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

exec ros2 "$@"
