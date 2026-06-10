#!/usr/bin/env bash
# Launch the full Gazebo + MoveIt + RViz simulation (RUN_GUIDE Option 2).
#
# Kills any stale Gazebo / MoveIt / RViz processes from a previous run, then
# sources ROS 2 Humble and this workspace, and launches gazebo.launch.py.

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "[run_gazebo] Killing stale processes..."
pkill -9 -f 'ros2 launch' 2>/dev/null || true
pkill -9 -x gzserver 2>/dev/null || true
pkill -9 -x gzclient 2>/dev/null || true
pkill -9 -f 'agrobot.world' 2>/dev/null || true
pkill -9 -f move_group 2>/dev/null || true
pkill -9 -f rviz2 2>/dev/null || true
pkill -9 -f robot_state_publisher 2>/dev/null || true
pkill -9 -f load_controller 2>/dev/null || true
pkill -9 -f scene_setup 2>/dev/null || true
pkill -9 -f pick_place 2>/dev/null || true
sleep 2

echo "[run_gazebo] Sourcing ROS 2 + workspace..."
source /opt/ros/humble/setup.bash
source "${WS_DIR}/install/setup.bash"

echo "[run_gazebo] Launching agrobot_moveit_config/gazebo.launch.py..."
exec ros2 launch agrobot_moveit_config gazebo.launch.py
