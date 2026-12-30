#!/usr/bin/env bash
# MoveIt demo: Orbbec camera + cucumber perception + cocoabot arm.
#
# The Orbbec driver lives in a separate workspace. Point ORBBEC_WS at it if it
# is not already on your environment, e.g.:
#   ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_demo.sh
#
# The physical arm stack (MoveIt config + ros_robot_controller serial driver)
# lives in cocoabot_ws. It is sourced automatically (override with
# COCOABOT_WS=...). If it cannot be found the arm is skipped and vision still
# runs (pass with_arm:=false to skip it explicitly). cocoabot_ws is read-only:
# this script only sources it, never modifies it.
#
#   COCOABOT_WS=/home/robotic/workspaces/cocoabot_ws ./run_demo.sh
#
# Real hardware: pass hardware:=true to also launch the joint_state -> bus-servo
# bridge (ros_robot_controller's robot_arm_controller) so the commanded arm moves
# the physical servos.
#
# Then verify in another terminal:
#   ros2 run cucumber_perception cucumber_seg_node --ros-args -p color_topic:=/camera/color/image_raw

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export FYP_ROOT="${FYP_ROOT:-$(cd "${WS_DIR}/../.." && pwd)}"
# cocoabot_ws: laptop default, then robot default (override with COCOABOT_WS=...).
if [[ -z "${COCOABOT_WS:-}" ]]; then
  for candidate in \
      "${WS_DIR}/../../../CocoaBot/cocoabot_ws" \
      "/home/robotic/workspaces/cocoabot_ws"; do
    if [[ -f "${candidate}/install/setup.bash" ]]; then
      COCOABOT_WS="${candidate}"
      break
    fi
  done
fi

SPLIT=false
for arg in "$@"; do
  case "$arg" in
    split_mode:=true) SPLIT=true ;;
  esac
done
# In split mode never kill processes belonging to another ROS session.
if [[ "$SPLIT" == false ]]; then
  echo "[run_demo] Killing stale perception/camera processes..."
  # Every node this stack can leave behind — missing entries here leak ~1 GB per
  # rerun (torch/CUDA contexts are large), so the whole set is cleared.
  for pat in cucumber_seg_node cucumber_analysis_node cucumber_depth_node \
             dashboard_bridge demo_controller \
             orbbec_camera_node robot_arm_controller ros_robot_controller move_group; do
    pkill -9 -f "${pat}" 2>/dev/null || true
  done
  sleep 1
fi

echo "[run_demo] Sourcing ROS 2 + workspaces..."
source /opt/ros/humble/setup.bash
if [[ -n "${ORBBEC_WS:-}" ]]; then
  if [[ -f "${ORBBEC_WS}/install/setup.bash" ]]; then
    source "${ORBBEC_WS}/install/setup.bash"
  elif [[ -f "${ORBBEC_WS}/setup.bash" ]]; then
    source "${ORBBEC_WS}/setup.bash"
  fi
fi
if [[ -n "${COCOABOT_WS:-}" ]] && [[ -f "${COCOABOT_WS}/install/setup.bash" ]]; then
  source "${COCOABOT_WS}/install/setup.bash"
elif [[ -n "${COCOABOT_WS:-}" ]] && [[ -f "${COCOABOT_WS}/setup.bash" ]]; then
  source "${COCOABOT_WS}/setup.bash"
else
  echo "[run_demo] WARNING: cocoabot_ws not found (COCOABOT_WS=${COCOABOT_WS:-unset}); arm will be skipped."
fi
source "${WS_DIR}/install/setup.bash"
if [[ "$SPLIT" == true ]]; then
  source "${WS_DIR}/scripts/ros_network_env.sh"
fi

# move_group is headless-safe (MoveIt 3D sensors are disabled in
# cucumber_bringup/cocoabot_arm.launch.py); RViz still needs a real DISPLAY.

# Sorting requires depth; homing still runs when grading-only mode is selected.
WITH_ARM="true"
WITH_SORT="true"
RUN_DEPTH="true"
SCAN_POSE="scanning"
ARGS=("$@")
CONTROLLER_ARGS=()
for a in "$@"; do
  case "$a" in
    with_arm:=*)  WITH_ARM="${a#with_arm:=}" ;;
    with_sort:=*) WITH_SORT="${a#with_sort:=}" ;;
    run_depth:=*) RUN_DEPTH="${a#run_depth:=}" ;;
    arm_start_pose:=*|arm_stop_pose:=*|arm_start_gripper:=*|arm_stop_gripper:=*)
      CONTROLLER_ARGS+=("${a#arm_}") ;;
    sort_scan_pose:=*)
      SCAN_POSE="${a#sort_scan_pose:=}"
      CONTROLLER_ARGS+=("${a#sort_}") ;;
    sort_approach_height_m:=*|sort_lift_height_m:=*|sort_pick_z_offset_m:=*|sort_confidence_floor:=*|sort_constrain_orientation:=*|sort_grasp_roll:=*|sort_grasp_pitch:=*)
      CONTROLLER_ARGS+=("${a#sort_}") ;;
  esac
done
if [[ "${RUN_DEPTH}" != "true" ]]; then WITH_SORT="false"; fi
CONTROLLER_ARGS+=("with_sort:=${WITH_SORT}")

if [[ "${WITH_SORT}" == "true" && "${WITH_ARM}" == "true" ]]; then
  echo "[run_demo] SORT ENABLED (demo_controller holds the '${SCAN_POSE}' pose)."
else
  echo "[run_demo] Sort DISABLED — pass with_sort:=true to move the arm after a grade."
fi

echo "[run_demo] Motion is gated on /cucumber/system_ready (MoveIt + controllers + camera + perception)."
echo "[run_demo] Launching cucumber_bringup/demo.launch.py..."

# The controller runs as a sibling launch, so Ctrl+C stops it before MoveIt
# and the servo bridge. The controller launch owns typed parameters and allows
# enough time for cancellation and the return-to-rest sequence.
set -m
ros2 launch cucumber_bringup demo.launch.py "${ARGS[@]}" run_demo_controller:=false \
  </dev/null &
LAUNCH_PID=$!

CONTROLLER_PID=""
if [[ "${WITH_ARM}" == "true" ]] && ros2 pkg prefix cocoabot_moveit_config >/dev/null 2>&1 && ros2 pkg prefix cucumber_control >/dev/null 2>&1; then
  ros2 launch cucumber_control demo_controller.launch.py "${CONTROLLER_ARGS[@]}" </dev/null &
  CONTROLLER_PID=$!
elif [[ "${WITH_ARM}" == "true" ]]; then
  echo "[run_demo] WARNING: arm packages unavailable; running vision only."
fi
set +m

shutdown() {
  trap - INT TERM
  echo "[run_demo] Shutdown requested."
  # Stop the controller launch first; it signals its node, which cancels
  # active motion and returns to rest before exiting.
  if [[ -n "${CONTROLLER_PID}" ]] && kill -0 "${CONTROLLER_PID}" 2>/dev/null; then
    echo "[run_demo] Stopping controller and returning arm to rest..."
    kill -INT "${CONTROLLER_PID}" 2>/dev/null || true
    for _ in $(seq 1 550); do
      kill -0 "${CONTROLLER_PID}" 2>/dev/null || break
      sleep 0.1
    done
    if kill -0 "${CONTROLLER_PID}" 2>/dev/null; then
      echo "[run_demo] WARNING: controller shutdown timed out; check arm before restarting."
      kill -KILL -- -"${CONTROLLER_PID}" 2>/dev/null || kill -KILL "${CONTROLLER_PID}" 2>/dev/null || true
    fi
    wait "${CONTROLLER_PID}" 2>/dev/null || true
  fi
  # 2) Now stop everything else.
  echo "[run_demo] Stopping remaining processes..."
  kill -INT -- -"${LAUNCH_PID}" 2>/dev/null || kill -INT "${LAUNCH_PID}" 2>/dev/null || true
  for _ in $(seq 1 100); do
    kill -0 "${LAUNCH_PID}" 2>/dev/null || break
    sleep 0.1
  done
  kill -KILL -- -"${LAUNCH_PID}" 2>/dev/null || true
  wait "${LAUNCH_PID}" 2>/dev/null || true
  exit 0
}

trap shutdown INT TERM
wait "${LAUNCH_PID}" || true
shutdown
