#!/usr/bin/env bash
# Module 1 vision bringup: Orbbec camera + cucumber_perception + cocoabot arm.
#
# The Orbbec driver lives in a separate workspace. Point ORBBEC_WS at it if it
# is not already on your environment, e.g.:
#   ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh
#
# The physical arm stack (MoveIt config + ros_robot_controller serial driver)
# lives in cocoabot_ws. It is sourced automatically (override with
# COCOABOT_WS=...). If it cannot be found the arm is skipped and vision still
# runs (pass with_arm:=false to skip it explicitly). cocoabot_ws is read-only:
# this script only sources it, never modifies it.
#
#   COCOABOT_WS=/home/robotic/workspaces/cocoabot_ws ./run_module1.sh
#
# Real hardware: pass hardware:=true to also launch the joint_state -> bus-servo
# bridge (ros_robot_controller's robot_arm_controller) so the commanded arm moves
# the physical servos.
#
# Then verify in another terminal:
#   ./scripts/verify_camera.sh
#   ros2 run cucumber_perception cucumber_seg_node --ros-args -p color_topic:=/camera/color/image_raw

set -e

WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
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

echo "[run_module1] Killing stale perception/camera processes..."
# Every node this stack can leave behind — missing entries here leak ~1 GB per
# rerun (torch/CUDA contexts are large), so the whole set is cleared.
for pat in cucumber_seg_node cucumber_analysis_node cucumber_depth_node \
           dashboard_bridge sort_controller arm_home \
           orbbec_camera_node robot_arm_controller ros_robot_controller move_group; do
  pkill -9 -f "${pat}" 2>/dev/null || true
done
sleep 1

echo "[run_module1] Sourcing ROS 2 + workspaces..."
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
  echo "[run_module1] WARNING: cocoabot_ws not found (COCOABOT_WS=${COCOABOT_WS:-unset}); arm will be skipped."
fi
source "${WS_DIR}/install/setup.bash"

# shellcheck source=scripts/ros_network_env.sh
source "${WS_DIR}/scripts/ros_network_env.sh"

# move_group is headless-safe (MoveIt 3D sensors are disabled in
# cucumber_bringup/cocoabot_arm.launch.py); RViz still needs a real DISPLAY.

# ── Parse launch arguments first (so with_sort can set sensible defaults) ─────
# with_sort:=true runs cucumber_control/sort_controller, which owns the grade→sort
# loop and moves the arm. Without it, grading happens but nothing acts on it.
# The arm's only pose is "scanning" (its startup pose), so no pose override is
# needed when sorting is enabled.
WITH_ARM="true"
WITH_SORT="false"
ARGS=("$@")
for a in "$@"; do
  case "$a" in
    with_arm:=*)  WITH_ARM="${a#with_arm:=}" ;;
    with_sort:=*) WITH_SORT="${a#with_sort:=}" ;;
  esac
done

# shellcheck source=scripts/dashboard_args.sh
source "${WS_DIR}/scripts/dashboard_args.sh"
apply_dashboard_defaults

if [[ "${WITH_SORT}" == "true" ]]; then
  echo "[run_module1] SORT ENABLED (sort_controller holds the 'scanning' pose)."
else
  echo "[run_module1] Sort DISABLED — pass with_sort:=true to move the arm after a grade."
fi

if [[ "${DASHBOARD_ENABLED}" == "true" ]]; then
  echo "[run_module1] Dashboard bridge: ${DASHBOARD_REST_URL} | ${DASHBOARD_WS_URL}"
fi

echo "[run_module1] Motion is gated on /cucumber/system_ready (MoveIt + controllers + camera + perception)."
echo "[run_module1] Launching cucumber_bringup/module1_only.launch.py..."

# arm_home must outlive the rest of the launch long enough to drive the arm back
# to rest. If it were launched by ros2 launch, Ctrl+C would tear down move_group
# and the controllers at the same instant, so the return-to-rest trajectory
# would hang and the node would be SIGKILLed. Instead we own its lifecycle here:
# launch the stack without arm_home, run it as a sibling, and on shutdown signal
# it first, wait for it to finish, and only then stop everything else.
set -m
ros2 launch cucumber_bringup module1_only.launch.py "${ARGS[@]}" run_arm_home:=false \
  </dev/null &
LAUNCH_PID=$!

# Parse the arm_* launch arguments so the external arm_home gets the same poses.
ARM_PARAMS=(--ros-args)
for a in "${ARGS[@]}"; do
  case "$a" in
    arm_start_pose:=*)    ARM_PARAMS+=(-p "start_pose:=${a#arm_start_pose:=}") ;;
    arm_stop_pose:=*)     ARM_PARAMS+=(-p "stop_pose:=${a#arm_stop_pose:=}") ;;
    arm_start_gripper:=*) ARM_PARAMS+=(-p "start_gripper:=${a#arm_start_gripper:=}") ;;
    arm_stop_gripper:=*)  ARM_PARAMS+=(-p "stop_gripper:=${a#arm_stop_gripper:=}") ;;
  esac
done

ARM_HOME_PID=""
if [[ "${WITH_ARM}" == "true" ]]; then
  ARM_HOME_EXE="$(ros2 pkg prefix cucumber_control 2>/dev/null || true)/lib/cucumber_control/arm_home"
  if [[ -x "${ARM_HOME_EXE}" ]]; then
    "${ARM_HOME_EXE}" "${ARM_PARAMS[@]}" </dev/null &
    ARM_HOME_PID=$!
  else
    echo "[run_module1] WARNING: cucumber_control/arm_home not found; arm won't home."
  fi
fi
set +m

shutdown() {
  trap - INT TERM
  echo "[run_module1] Shutdown requested."
  # 1) Return the arm to rest first, while move_group + controllers are alive.
  if [[ -n "${ARM_HOME_PID}" ]] && kill -0 "${ARM_HOME_PID}" 2>/dev/null; then
    echo "[run_module1] Returning arm to rest before stopping..."
    kill -INT "${ARM_HOME_PID}" 2>/dev/null || true
    for _ in $(seq 1 200); do
      kill -0 "${ARM_HOME_PID}" 2>/dev/null || break
      sleep 0.1
    done
    if kill -0 "${ARM_HOME_PID}" 2>/dev/null; then
      echo "[run_module1] WARNING: arm_home did not finish; killing anyway."
      kill -TERM "${ARM_HOME_PID}" 2>/dev/null || true
    fi
    wait "${ARM_HOME_PID}" 2>/dev/null || true
  fi
  # 2) Now stop everything else.
  echo "[run_module1] Stopping remaining processes..."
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
