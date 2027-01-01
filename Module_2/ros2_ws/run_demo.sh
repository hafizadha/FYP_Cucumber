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
# cocoabot_ws: laptop default, then robot default (override with COCOABOT_WS=...).
if [[ -z "${COCOABOT_WS:-}" ]]; then
  for candidate in \
      "${workspaceDir}/../../../CocoaBot/cocoabot_ws" \
      "/home/robotic/workspaces/cocoabot_ws"; do
    if [[ -f "${candidate}/install/setup.bash" ]]; then
      COCOABOT_WS="${candidate}"
      break
    fi
  done
fi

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
fi
source "${workspaceDir}/install/setup.bash"

# Stop before launching any processes if the hardware workspaces are missing.
for packageName in orbbec_camera cocoabot_moveit_config ros_robot_controller; do
  if ! ros2 pkg prefix "$packageName" >/dev/null 2>&1; then
    echo "[run_demo] Missing $packageName. Source the camera and arm workspaces or set ORBBEC_WS and COCOABOT_WS." >&2
    exit 1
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
echo "[run_demo] Starting physical sorting with scan pose: $scanPose"
set -m
ros2 launch cucumber_bringup demo.launch.py </dev/null &
stackProcessId=$!
ros2 launch cucumber_control sort_controller.launch.py "sort_scan_pose:=$scanPose" </dev/null &
controllerProcessId=$!
set +m

status=0
wait -n "$stackProcessId" "$controllerProcessId" || status=$?
shutdown
exit "$status"
