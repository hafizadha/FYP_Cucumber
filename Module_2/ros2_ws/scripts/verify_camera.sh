#!/usr/bin/env bash
# Verify the Orbbec camera bring-up required by PLAN.md Week 1:
#   * expected colour/depth/camera_info topics exist
#   * colour + depth stream rates, image encodings and dimensions
#   * camera_info intrinsics are non-NaN (factory calibration)
#   * TF tree on BOTH /tf (dynamic) and /tf_static (latched)
#   * the colour/depth optical-frame chains
#
# NOTE on the Orbbec driver (OrbbecSDK_ROS2):
#   * /camera/color/image_raw is published as `rgb8` (RGB order, not BGR).
#     Consumers using OpenCV must request bgr8 via cv_bridge.
#   * CameraInfo.header is left unset by the driver, so frame_id is '' and
#     stamp is 0 on camera_info topics. Images/point clouds carry the real
#     optical frame instead.
#   * With tf_publish_rate > 0 the driver publishes transforms on /tf
#     (dynamic), not /tf_static. This script checks both.
#
# Usage:
#   ./scripts/verify_camera.sh [camera_name] [root_frame]
#
#   camera_name  default: camera
#   root_frame   default: auto-detected (falls back to camera_link)
#
# Run in a second terminal while the camera is up, e.g.
#   ros2 launch orbbec_camera gemini.launch.xml
#   (or ros2 launch cucumber_bringup camera.launch.py)

set -o pipefail

CAMERA_NAME="${1:-camera}"
ROOT_FRAME="${2:-}"
WS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

source /opt/ros/humble/setup.bash
if [[ -f "${WS_DIR}/install/setup.bash" ]]; then
  source "${WS_DIR}/install/setup.bash"
fi

COLOR_TOPIC="/${CAMERA_NAME}/color/image_raw"
DEPTH_TOPIC="/${CAMERA_NAME}/depth/image_raw"
COLOR_INFO="/${CAMERA_NAME}/color/camera_info"
DEPTH_INFO="/${CAMERA_NAME}/depth/camera_info"

hr() { printf '%s\n' "───────────────────────────────────────────────────────────────"; }
val() { sed -E 's/^[[:space:]]*[A-Za-z_.]+:[[:space:]]*//; s/[[:space:]]+$//' | tr -d "\"'" ; }

echo "==================================================================="
echo " Camera: ${CAMERA_NAME}"
echo " Colour : ${COLOR_TOPIC}"
echo " Depth  : ${DEPTH_TOPIC}"
echo " Info   : ${COLOR_INFO}"
echo "==================================================================="

TOPIC_LIST="$(ros2 topic list 2>/dev/null || true)"
has_topic() { grep -qx "$1" <<<"${TOPIC_LIST}"; }

echo; hr; echo " ros2 topic list (camera)"; hr
grep -E "${CAMERA_NAME}" <<<"${TOPIC_LIST}" || echo "  (no camera topics found)"

# --- stream rate ------------------------------------------------------
# Capture stderr+stdout; a successful reading prints "average rate: N".
check_rate() {
  local topic="$1"
  echo; hr; echo " ${topic}"; hr
  if ! has_topic "${topic}"; then echo "  MISSING"; return 1; fi
  local out
  out="$(timeout 4 ros2 topic hz "${topic}" 2>/dev/null)"
  if grep -q "average rate" <<<"${out}"; then
    grep -m1 "average rate" <<<"${out}" | sed 's/^[[:space:]]*/  /'
  else
    echo "  no messages in 4 s"
    return 1
  fi
}
check_rate "${COLOR_TOPIC}" || true
check_rate "${DEPTH_TOPIC}" || true

# --- image encoding + dimensions -------------------------------------
get_field() { # topic field
  timeout 5 ros2 topic echo --once --field "$2" "$1" 2>/dev/null | head -1 | val
}
check_image() {
  local topic="$1" label="$2" expect="$3"
  echo; hr; echo " ${label} image (encoding / size): ${topic}"; hr
  if ! has_topic "${topic}"; then echo "  MISSING"; return 1; fi
  local enc w h
  enc="$(get_field "${topic}" encoding)"
  w="$(get_field "${topic}" width)"
  h="$(get_field "${topic}" height)"
  echo "  encoding: ${enc:-<none>}"
  echo "  size    : ${w:-?}x${h:-?}"
  if [[ -n "${expect}" && "${enc}" != "${expect}" ]]; then
    echo "  NOTE: expected '${expect}' for this driver."
  fi
  if [[ "${enc}" == "rgb8" ]]; then
    echo "  -> RGB channel order (NOT bgr8). OpenCV consumers must convert."
  fi
}
check_image "${COLOR_TOPIC}" "Colour" "rgb8"
check_image "${DEPTH_TOPIC}" "Depth" "16UC1"

# --- camera_info ------------------------------------------------------
check_info() {
  local topic="$1" label="$2"
  echo; hr; echo " ${label} camera_info (intrinsics): ${topic}"; hr
  if ! has_topic "${topic}"; then echo "  MISSING"; return 1; fi
  local out fid wh
  out="$(timeout 5 ros2 topic echo --once "${topic}" 2>/dev/null)"
  if [[ -z "${out}" ]]; then echo "  no message"; return 1; fi
  wh="$(grep -E '^(height|width):' <<<"${out}" | tr '\n' ' ')"
  fid="$(grep -m1 'frame_id:' <<<"${out}" | val)"
  echo "  ${wh}"
  echo "  frame_id: '${fid}'"
  if [[ -z "${fid}" ]]; then
    echo "  NOTE: empty frame_id is an Orbbec driver quirk (CameraInfo header unset)."
  fi
  if grep -qiE '\bnan\b' <<<"${out}"; then
    echo "  WARNING: NaN found in camera_info — factory intrinsics invalid!"
  else
    echo "  intrinsics: present (no NaN)"
  fi
}
check_info "${COLOR_INFO}" "Colour"
check_info "${DEPTH_INFO}" "Depth"

# --- TF ---------------------------------------------------------------
echo; hr; echo " TF frames (/tf and /tf_static)"; hr
tf_frames() { # topic kind(parent|child) [extra ros2 echo args...]
  local topic="$1" kind="$2"; shift 2
  local pat
  if [[ "${kind}" == parent ]]; then
    pat='^[[:space:]]*frame_id:'
  else
    pat='^[[:space:]]*child_frame_id:'
  fi
  timeout 4 ros2 topic echo --once "${topic}" "$@" 2>/dev/null \
    | grep -E "${pat}" \
    | sed -E 's/^[[:space:]]*(child_)?frame_id:[[:space:]]*//; s/[[:space:]]+$//' \
    | tr -d "\"'"
}

PARENTS="$( { tf_frames /tf parent
              tf_frames /tf_static parent --qos-durability transient_local; } \
            | grep -v '^[[:space:]]*$' | sort -u )"
CHILDREN="$( { tf_frames /tf child
               tf_frames /tf_static child --qos-durability transient_local; } \
             | grep -v '^[[:space:]]*$' | sort -u )"
ALL_FRAMES="$( { echo "${PARENTS}"; echo "${CHILDREN}"; } | grep -v '^[[:space:]]*$' | sort -u )"

if [[ -z "${ALL_FRAMES}" ]]; then
  echo "  no TF frames seen on /tf or /tf_static"
  echo "  -> is the camera node running with publish_tf:=true?"
else
  echo "  frames seen:"
  sed 's/^[[:space:]]*/    /; s/$//' <<<"${ALL_FRAMES}"
fi

if [[ -z "${ROOT_FRAME}" ]]; then
  if [[ -n "${PARENTS}" && -n "${CHILDREN}" ]]; then
    ROOT_FRAME="$(comm -23 <(printf '%s\n' "${PARENTS}") \
                         <(printf '%s\n' "${CHILDREN}") | grep -v '^[[:space:]]*$' | head -1)"
  fi
  ROOT_FRAME="${ROOT_FRAME:-camera_link}"
fi
echo "  root frame: ${ROOT_FRAME}"

check_tf() {
  local target="$1"
  echo; hr; echo " tf2_echo ${ROOT_FRAME} -> ${target}"; hr
  local out
  out="$(timeout 5 ros2 run tf2_ros tf2_echo "${ROOT_FRAME}" "${target}" 2>&1)"
  if grep -q "Translation" <<<"${out}"; then
    grep -m1 -A3 "Translation" <<<"${out}" | sed 's/^[[:space:]]*/  /'
  else
    grep -m1 -E "does not exist|Invalid frame|Waiting" <<<"${out}" \
      | sed 's/^[[:space:]]*/  /' || echo "  (no transform found)"
  fi
}
check_tf "${CAMERA_NAME}_color_optical_frame"
check_tf "${CAMERA_NAME}_depth_optical_frame"

echo; hr; echo " Done."; hr
echo "Expected: colour encoding 'rgb8' at ~30 Hz, non-NaN camera_info, and"
echo "optical-frame transforms reachable from ${ROOT_FRAME} (on /tf or /tf_static)."
