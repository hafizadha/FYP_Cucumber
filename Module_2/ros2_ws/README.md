# Module 2 — How to Run (Week 1–2: camera, perception, analysis/grade)

> On the `optimize` branch, use [OPTIMIZE_ETHERNET.md](OPTIMIZE_ETHERNET.md) for the current Jetson/laptop split, build steps, frame-rate controls, and measurement procedure.


Everything here lives in `Module_2/ros2_ws`. This workspace only *consumes* the
Orbbec camera driver; it does not contain it. The physical arm stack lives in
`cocoabot_ws` (read-only) and is not needed for Week 1 (vision only).

Tested on ROS 2 Humble.

---

## 1. Prerequisites (one-time)

- ROS 2 Humble sourced: `/opt/ros/humble/setup.bash`
- Orbbec driver workspace already built, e.g.
  `/home/robotic/workspaces/ros2_ws/install` (provides `orbbec_camera`).
- Python runtime deps on the **system** interpreter (`/usr/bin/python3`):
  `rclpy`, `cv_bridge`, `opencv-python`, `numpy`, `torch`, `ultralytics`.
  Check:
  ```bash
  python3 -c "import cv2, torch, ultralytics, cv_bridge; print('deps ok')"
  ```
- Module 1 weights must exist:
  `models/cuke_seg.pt` (default, read via
  `Module_1/config.yaml`).

---

## 2. Build

```bash
cd Module_2/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
```

Packages: `cucumber_msgs`, `cucumber_perception`, `cucumber_bringup`.

---

## 3. Run

### Option A — camera + perception together (recommended)

```bash
cd Module_2/ros2_ws
ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh
```

`run_module1.sh` kills stale nodes, sources ROS + the Orbbec workspace + this
workspace, and launches `module1_only.launch.py`.

Any launch argument can be appended, e.g.:

```bash
ORBBEC_WS=/home/robotic/workspaces/ros2_ws ./run_module1.sh \
  camera_name:=camera conf:=0.6 process_rate_hz:=5.0
```

### Option B — camera and perception in separate terminals

Terminal 1 (camera, from the Orbbec workspace):
```bash
source /opt/ros/humble/setup.bash
source /home/robotic/workspaces/ros2_ws/install/setup.bash
ros2 launch orbbec_camera gemini.launch.xml
```

Terminal 2 (perception):
```bash
cd Module_2/ros2_ws
source /opt/ros/humble/setup.bash
source install/setup.bash
ros2 launch cucumber_perception perception.launch.py color_topic:=/camera/color/image_raw
```

### Option C — node only (no launch file)

```bash
cd Module_2/ros2_ws
source /opt/ros/humble/setup.bash && source install/setup.bash
ros2 run cucumber_perception cucumber_seg_node --ros-args \
  -p color_topic:=/camera/color/image_raw \
  -p conf:=0.8 \
  -p process_rate_hz:=10.0
```

Useful overrides (see `src/cucumber_perception/config/perception.yaml`):

| Parameter | Default | Meaning |
|---|---|---|
| `color_topic` | `/camera/color/image_raw` | colour stream to subscribe |
| `weights` | `""` → Module 1 `cuke_seg.pt` | YOLOv11-seg weights path |
| `imgsz` / `conf` / `iou` | `1024` / `0.8` / `0.7` | inference settings |
| `retina_masks` | `true` | full-res masks |
| `process_rate_hz` | `10.0` | detection cadence (`0` = every frame) |
| `device` | `""` (auto) | `cpu` / `cuda:0` |
| `publish_mask` / `publish_roi` | `true` / `true` | payload toggles |

`perception.launch.py` also starts the **Week 2 analysis node**
(`cucumber_analysis_node`) which consumes `/cucumber/detections`, applies the
stability gate, freezes the ROI and publishes the grade. Disable it with
`run_analysis:=false`. Its own parameters live in the
`/cucumber_analysis_node` section of the same YAML:

| Parameter | Default | Meaning |
|---|---|---|
| `settle_frames` | `5` | N consecutive still frames before cropping |
| `settle_eps_centroid_px` | `5.0` | max centroid move (px) to count as still |
| `settle_eps_area_frac` | `0.05` | max mask-area change (fraction) to count as still |
| `settle_timeout_s` | `3.0` | settle anyway after this long (fallback) |
| `detection_lost_s` | `0.8` | gap (s) that resets the settle counter (must exceed the YOLO period) |
| `rearm_gap_s` | `1.0` | absence (s) after a grade before re-arming |
| `warm_up` | `true` | prime skan/Numba JIT + colour + defect model in a background thread so the first grade is fast |
| `load_defect_model` | `true` | load Module 1's rot/scar model |

---

## 4. Verify it is working

In a second terminal (while the camera + perception run):

```bash
cd Module_2/ros2_ws
./scripts/verify_camera.sh
```

That checks the camera topics, stream rates, image encodings/dimensions,
`camera_info` intrinsics, and the TF tree on **both** `/tf` and `/tf_static`.
Or manually:

```bash
source /opt/ros/humble/setup.bash
source /home/robotic/workspaces/ros2_ws/install/setup.bash
source Module_2/ros2_ws/install/setup.bash

ros2 topic list | grep -E "camera|cucumber"
ros2 topic hz /camera/color/image_raw
ros2 topic echo /camera/color/image_raw --once --field encoding   # -> rgb8
ros2 topic echo /cucumber/detections --once     # one detection
ros2 topic hz /cucumber/vis_frame
ros2 topic echo /cucumber/grade_result          # stable ROI -> A/B/C + flags
```

Place a cucumber in view and hold it still for ~5 frames; `/cucumber/grade_result`
then publishes once. Removing it re-arms the node for the next cucumber.

Visualise the annotated stream:

```bash
ros2 run rqt_image_view rqt_image_view
# then pick /cucumber/vis_frame
```

RViz:
```bash
rviz2
# Add -> Image -> Topic: /cucumber/vis_frame
```

Success = live single-instance detection in `/cucumber/detections` and the
annotated image in `/cucumber/vis_frame`.

---

## 5. Topics produced

| Topic | Type | Notes |
|---|---|---|
| `/cucumber/detections` | `cucumber_msgs/CucumberDetection` | one highest-confidence instance; nothing published when no cucumber |
| `/cucumber/vis_frame` | `sensor_msgs/Image` (`bgr8`) | annotated frame for RViz / rqt |
| `/cucumber/curvature_result` | `cucumber_msgs/CurvatureResult` | curvature category/ratio (Week 2) |
| `/cucumber/colour_result` | `cucumber_msgs/ColourResult` | colour grade + yellow/green/glare % (Week 2) |
| `/cucumber/defect_result` | `cucumber_msgs/DefectResult` | rot/scar % + category (Week 2) |
| `/cucumber/grade_result` | `cucumber_msgs/GradeResult` | final A/B/C + flags; `pick_xyz` zero until Week 3 |

> Analysis deps: `scikit-image` + `skan` (curvature), `supervision` (defects).
> If missing, the node logs a warning and reports that criterion `UNKNOWN`
> (colour + grading still run). Keep `numpy<2` — `cv_bridge` is built against
> the NumPy 1.x ABI.

---

## 6. Camera calibration & colour notes (Week 1 verified)

**Device:** Orbbec Gemini / Gemini Max (`2bc5:0614` depth + `2bc5:0511` RGB).
Launch with `gemini.launch.xml`; the `astra*.launch.xml` variants request
640x480 depth/IR modes this device rejects.

**Intrinsics — factory calibrated, no checkerboard required.** Verified on this
unit at 640x480:

| Stream | K (fx, fy, cx, cy) | D |
|---|---|---|
| Colour | 453.85, 453.85, 327.15, 239.83 | [0.0497, -0.073, 0, 0, 0] |
| Depth  | 453.85, 453.85, 327.15, 239.83 | [0, 0, 0, 0, 0] |

`verify_camera.sh` re-checks that `camera_info` contains no NaN. If a future
unit reports NaN (known Astra Pro / USB 2.0 issue), load a YAML through the
driver's `color_info_url` / `ir_info_url` arguments.

**Channel order — RGB, not BGR.** `/camera/color/image_raw` is published with
encoding `rgb8` (the driver converts MJPG to RGB888). OpenCV consumers must
request `bgr8` via cv_bridge — `cucumber_seg_node.py` already does this.

**Known driver quirks (upstream, not bugs in this repo):**
- `camera_info` messages have an **empty `frame_id`** and zero `stamp`; the
  image/point-cloud headers carry the real optical frame instead.
- Transforms are published on **`/tf` (dynamic)**, not `/tf_static`, while
  `tf_publish_rate > 0` (the launch default), so `/tf_static` is empty.
- Colour and depth report the same `K` because the driver caches one
  calibration parameter set per device; the colour distortion `D` is non-zero
  and distinct.

**Open item:** colour-specific calibration (e.g. a grey/white reference card)
to remove lighting / auto-exposure drift. This belongs to the FYP 2 empirical
threshold calibration (`docs/Viva_Defense/FYP2_Next_Steps.md`), not to the
geometric intrinsics above.

---

## 7. Troubleshooting

- **`ModuleNotFoundError: No module named 'ultralytics'`** — install it on the
  system interpreter (`python3 -m pip install ultralytics`), or point `device`
  and run the node under the same Python that ROS uses.
- **`orbbec_camera` not found / package share dir missing** — you did not source
  the Orbbec workspace. Set `ORBBEC_WS` or source it manually (Section 3B).
- **No `/cucumber/detections`** — check `/camera/color/image_raw` has frames and
  lower `conf` (e.g. `0.5`). Nothing is published by design when no cucumber is
  detected.
- **`incompatible QoS` warning** — the node subscribes to the camera with
  best-effort sensor QoS and publishes `/cucumber/vis_frame` as reliable, which
  matches rqt/RViz. If a custom subscriber is best-effort-only, adjust its QoS.
- **TF conflict on `camera_link`** — the Orbbec driver publishes its own root
  frame named `camera_link`, which also exists in the robot URDF (fixed to
  `link_5`). Do not run the arm URDF and the camera with both claiming
  `camera_link`; this is resolved during hand-eye calibration (Week 5).
- **Colours look swapped (red/blue)** — the driver publishes `/camera/color` as
  `rgb8`. Always request `bgr8` through cv_bridge; tools that assume BGR when
  reading the raw topic will show swapped channels.
- **`camera_info.frame_id` empty / `/tf_static` empty** — expected Orbbec driver
  behaviour. Read frames from the image/point-cloud headers, and inspect `/tf`
  (the updated `verify_camera.sh` reads both `/tf` and `/tf_static`).

---

## 8. Package layout

```
Module_2/ros2_ws/
├── run_module1.sh                     # camera + perception one-shot
├── scripts/verify_camera.sh           # topic / TF checks
└── src/
    ├── cucumber_msgs/                 # 6 custom messages
    ├── cucumber_perception/           # cucumber_seg_node + cucumber_analysis_node
    │                                  #   + stability.py + config + launch
    └── cucumber_bringup/              # camera.launch.py, module1_only.launch.py
```

Module 1 analysis code (curvature / colour / defects / grading) is reused as an
imported library via `cucumber_perception/module1.py`; it is not copied.
