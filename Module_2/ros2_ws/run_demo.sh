#!/usr/bin/env bash
# Run the physical CocoaBot sorting demo with registered Orbbec depth.
set -e

scanPose=scanning
case "${1:-}" in
  "") ;;
  -h|--help)
    echo "Usage: $0 [sort_scan_pose:=scanning|sort_scan_pose:=detect]"
    exit 0
    ;;
  sort_scan_pose:=scanning|sort_scan_pose:=detect)
    scanPose="${1#sort_scan_pose:=}"
    ;;
  *)
    echo "Usage: $0 [sort_scan_pose:=scanning|sort_scan_pose:=detect]" >&2
    exit 2
    ;;
esac
if (( $# > 1 )); then
  echo "Only sort_scan_pose may be supplied." >&2
  exit 2
fi

workspaceDir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export FYP_ROOT="${FYP_ROOT:-$(cd "${workspaceDir}/../.." && pwd)}"
ORBBEC_WS="${ORBBEC_WS:-/home/robotic/workspaces/ros2_ws}"
COCOABOT_WS="${COCOABOT_WS:-/home/robotic/workspaces/cocoabot_ws}"

sortingAvailable=true
for packageName in orbbec_camera cocoabot_moveit_config ros_robot_controller; do
  if ! ros2 pkg prefix "$packageName" >/dev/null 2>&1; then
    sortingAvailable=false
  fi
done

stackProcessId=""
controllerProcessId=""

stopLaunch() {
  local processId="$1"
  local maxChecks="$2"
  local check

  if [[ -z "$processId" ]]; then
    return
  fi
  if [[ "$processId" == "$controllerProcessId" ]]; then
    kill -INT "$processId" 2>/dev/null || true
  else
    kill -INT -- "-$processId" 2>/dev/null || kill -INT "$processId" 2>/dev/null || true
  fi
  for ((check = 0; check < maxChecks; check++)); do
    kill -0 "$processId" 2>/dev/null || break
    sleep 0.1
  done
  if kill -0 "$processId" 2>/dev/null; then
    echo "[run_demo] Launch $processId timed out during shutdown." >&2
    kill -KILL -- "-$processId" 2>/dev/null || kill -KILL "$processId" 2>/dev/null || true
  fi
  wait "$processId" 2>/dev/null || true
}

shutdown() {
  trap '' INT TERM
  echo "[run_demo] Stopping the controller before the arm stack."
  stopLaunch "$controllerProcessId" 550
  stopLaunch "$stackProcessId" 100
}

trap 'shutdown; exit 130' INT
trap 'shutdown; exit 143' TERM

# Separate process groups let the controller return to rest while MoveIt is up.
set -m
ros2 launch cucumber_bringup demo.launch.py </dev/null &
stackProcessId=$!
if [[ "$sortingAvailable" == true ]]; then
  echo "[run_demo] Starting physical sorting with scan pose: $scanPose"
  ros2 launch cucumber_control sort_controller.launch.py "sort_scan_pose:=$scanPose" </dev/null &
  controllerProcessId=$!
else
  echo "[run_demo] Starting the available stack. Physical sorting requires Orbbec ($ORBBEC_WS) and CocoaBot ($COCOABOT_WS)." >&2
fi
set +m

status=0
if [[ -n "$controllerProcessId" ]]; then
  wait -n "$stackProcessId" "$controllerProcessId" || status=$?
else
  wait "$stackProcessId" || status=$?
fi
shutdown
exit "$status"
