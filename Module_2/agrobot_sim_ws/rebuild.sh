#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
colcon build --packages-select agrobot_scene agrobot_description agrobot_moveit_config
source install/setup.bash
