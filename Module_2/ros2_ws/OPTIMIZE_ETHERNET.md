# Optimize branch: Jetson + laptop over Ethernet

The existing split is retained: the Jetson runs the camera, depth/TF and arm
control; the laptop runs YOLO segmentation, grading, inspection-image rendering,
and the dashboard bridge. Both machines need this branch and a built ROS 2
workspace. No robot hardware is started by the verification commands below.

## What changes

| Work | Jetson | Laptop |
|---|---|---|
| Camera and registered depth | Original camera topics and rates | No raw depth subscription |
| Colour for inference | Forward the latest original image, at most 15 Hz | Subscribe to `/cucumber/inference/image_raw` |
| Segmentation and grading | Existing remote detection/depth exchange | Original model, 1024 inference size, thresholds and masks |
| Live dashboard | No extra robot camera subscription required | Serve the YOLO-annotated preview at up to 15 FPS |
| Defect model | Not loaded by the split robot launch | Keep resident between cucumbers |
| Arm and TF | Existing local controllers and transforms | No hardware drivers |

The forwarder preserves every selected image's pixels, dimensions, timestamp,
and frame ID. It does not resize or JPEG-compress inference inputs. It keeps
one pending image, sends nothing without subscribers, and never repeats an old
image when the camera stops. The segmentation subscription also keeps one
pending frame rather than processing a history of camera frames.

At the configured 640×480 BGR8 camera size, 30 frames/s contains about
27.6 MB/s of image payload; 15 frames/s contains about 13.8 MB/s. This is a
**50% reduction in colour payload on this path**, before DDS/network overhead.
Actual link use depends on other subscribers and topics and must be measured.
Camera acquisition remains at its supported 30 Hz; do not force an unsupported
15 Hz profile in the Orbbec driver.

## Build on both machines

From `FYP_Cucumber/Module_2/ros2_ws`:

```bash
source /opt/ros/humble/setup.bash
colcon build --symlink-install --packages-select \
  cucumber_msgs cucumber_perception cucumber_control cucumber_bringup cucumber_telemetry
source install/setup.bash
```

The robot still needs the existing Orbbec and CocoaBot overlays sourced by its
launch scripts. Rebuild on the Jetson as well as the laptop: this adds the
`color_forward_node` executable.

Use the same `ROS_DOMAIN_ID` on both machines and ensure ROS discovery works on
the Ethernet link. Preserve the working DDS/interface configuration. For example,
if you currently use domain 0, keep it on both; do not change domains as part of
this optimization. `ROS_LOCALHOST_ONLY` must not be `1` for cross-machine ROS.

## Run

1. **Robot:** use the existing `./run_demo.sh` or `./run_autonomous.sh` command
   and its existing hardware arguments. Both now launch the colour forwarder by
   default. No change to arm poses, movement limits, or controllers is required.
2. **Laptop, terminal 1**, from `Module_2/ros2_ws`:
   ```bash
   ./scripts/run_laptop_perception.sh
   ```
   Device selection is automatic (CUDA when available, CPU otherwise). Override
   with `CUCUMBER_DEVICE=cuda:0` or `CUCUMBER_DEVICE=cpu` if needed. The script
   accepts launch overrides, and no longer force-kills other perception sessions.
   Stop an existing launch with Ctrl+C before starting it again.
3. **Laptop, terminal 2**, from the same directory:
   ```bash
   ./scripts/run_laptop_dashboard.sh
   ```
   This starts telemetry on the laptop and serves the YOLO-annotated preview
   from /cucumber/vis_frame. The feed can slow down during inference and pauses
   while scanning is disabled. The bridge reads grading images from the same
   laptop output directory. Run one bridge per port pair.

   YOLO draws each box and mask into the image it processed. The bridge keeps
   one pending camera update per browser connection and stops serving the last
   JPEG after four seconds without a new annotated frame.
4. **Laptop browser:** start the existing dashboard (`npm run dev` in
   `cucumber-dashboard`) and set its API to `http://localhost:8000` and WebSocket
   to `ws://localhost:8765/live` when connecting directly to the ROS bridge.

The ROS bridge does not implement manual uploads or deletion. To keep those
features through the separate dashboard backend, use distinct local ports:

```bash
# In cucumber-dashboard; bridge is already running on laptop :8000/:8765.
DASHBOARD_PORT=8001 \
ROBOT_API_BASE_URL=http://127.0.0.1:8000 \
ROBOT_WS_URL=ws://127.0.0.1:8765/live npm run server
```

For that mode, set the browser API to `http://localhost:8001` and WebSocket to
`ws://localhost:8001/live`. Despite their environment-variable names, these
upstream URLs refer to the ROS bridge now running on the laptop. The dashboard
backend and ROS bridge must not both bind port 8000.

## Verify and measure

On the laptop, after both launches are running:

```bash
ros2 topic hz /cucumber/inference/image_raw
ros2 topic hz /cucumber/detections
ros2 topic hz /cucumber/vis_frame
curl -s http://localhost:8000/health
```

Expected bounds: forwarded colour at most 15 Hz; detections at most 15 Hz
when scanning and an object is detected. The dashboard targets up to 15 FPS
and can only update as fast as the annotated frames arrive.
Detection absence during sorting is intentional. Confirm a full detect → settle
→ grade → sort cycle, record images, and re-arming with the real hardware.

Compare the same scene and number of grading cycles before/after. On the Jetson,
record `tegrastats`; on each machine, read `ip -s link show <ethernet-interface>`
before and after a fixed interval to compare bytes and drops. Also compare
first-grade latency, repeated-grade latency, and complete sort-cycle duration.
The payload calculation above is not a measured Jetson CPU/GPU or latency result.

Avoid subscribing to `/camera/color/image_raw` from the laptop during normal
operation: that brings the full-rate stream over Ethernet again and bypasses
the saving. Depth stays robot-side. A laptop dashboard bridge must consume the
local preview topic, as the supplied dashboard script does.

## Tuning and fallback

The 15 Hz cap matches the existing laptop inference target. Reduce it only after
checking settle time and detection-loss behavior; the analysis loss timeout is
0.8 seconds, so very low frame rates can prevent settling.

```bash
# Robot: an alternative cap (match laptop process_rate_hz).
./run_demo.sh forward_color_rate_hz:=10.0
# Laptop:
./scripts/run_laptop_perception.sh process_rate_hz:=10.0
```

To compare with the previous raw stream without undoing source changes:

```bash
# Robot: retain your other normal launch arguments.
./run_demo.sh forward_color:=false
# Laptop:
./scripts/run_laptop_perception.sh color_topic:=/camera/color/image_raw
```

`run_autonomous.sh` supports the same forwarding arguments. Custom camera
names are supported; `forward_color_topic` changes the output topic if needed.
The standalone `run_module1.sh` flow remains separate and does not automatically
start the new forwarder.

To remove the preview cap, pass `-p frame_throttle_hz:=0.0` to the laptop dashboard script. To restore defect
idle unloading, pass `defect_model_idle_unload_s:=30.0` to laptop perception.
These are runtime options; no branch switch is needed.

## Development validation

Five ROS packages built successfully in an isolated build directory. The 45
selected perception, telemetry and control tests passed, including new checks
for latest-frame scheduling, scan-latch clearing, preview conversion throttling,
and detection publication independent of preview rendering. A local ROS
transport smoke test sent 60 simulated camera messages and received 29 forwarded
messages at the 15 Hz cap, with original pixels and headers preserved. This
checks software behavior locally; Jetson load, real Ethernet behavior, grading
accuracy and physical sort-cycle timings still require hardware validation.
