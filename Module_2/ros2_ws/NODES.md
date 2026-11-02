# Node Guide — Perception → Sort → Dashboard

> This document explains the six nodes that make the sorting loop work:
>
> - `cucumber_seg_node`
> - `cucumber_depth_node`
> - `cucumber_analysis_node`
> - `sort_controller`
> - `moveit_interface` (helper library, not a standalone node)
> - `dashboard_bridge`
>
> For the full arm-depth math see `ARM_MOVEMENT.md`. For the whole system see
> `ARCHITECTURE.md`.

---

## 1. Node map

```
                         ┌──────────────────── PERCEPTION ────────────────────┐
                         │                                                    │
 /camera/color/image_raw │  cucumber_seg_node                                 │
 ────────────────────────┼─▶  YOLOv11-seg → best instance → ROI + mask        │
                         │         │                                          │
                         │         │ /cucumber/detections                     │
                         │         ▼                                          │
 /camera/depth/image_raw │  cucumber_depth_node                               │
 /camera/color/camera_info┼─▶  median Z + pinhole X/Y + TF → base_link        │
                         │         │                                          │
                         │         │ /cucumber/depth_result                   │
                         │         ▼                                          │
                         │  cucumber_analysis_node                            │
                         │    stability gate → grade → attach grasp           │
                         └─────────┬──────────────────────────────────────────┘
                                   │ /cucumber/grade_result
                                   ▼
                         ┌──────────────────── CONTROL ──────────────────────┐
                         │  sort_controller                                  │
                         │    safety gate → FSM → grasp/lift/bin             │
                         │         │                                         │
                         │         ▼                                         │
                         │  moveit_interface                                 │
                         │    MoveGroup (arm) + JTC (gripper)                │
                         └─────────┬─────────────────────────────────────────┘
                                   │
                                   ▼
                         move_group / ros2_control / hardware

 /cucumber/vis_frame ──────────────┐
 /cucumber/detections ─────────────┤
 /cucumber/curvature_result ───────┤
 /cucumber/colour_result ──────────┼──▶ dashboard_bridge ──▶ REST + WebSocket
 /cucumber/defect_result ──────────┤
 /cucumber/grade_result ───────────┤
 /cucumber/scan_enable ────────────┘
```

**Critical path:** camera → seg → depth → analysis → `sort_controller` →
MoveIt. `dashboard_bridge` is a passive observer and is **not** required for
sorting.

---

## 2. Topic contract between the nodes

| Topic | Type | Produced by | Consumed by |
|---|---|---|---|
| `/cucumber/detections` | `CucumberDetection` | `cucumber_seg_node` | depth, analysis, dashboard |
| `/cucumber/depth_result` | `Depth3DResult` | `cucumber_depth_node` | analysis |
| `/cucumber/curvature_result` | `CurvatureResult` | `cucumber_analysis_node` | dashboard |
| `/cucumber/colour_result` | `ColourResult` | `cucumber_analysis_node` | dashboard |
| `/cucumber/defect_result` | `DefectResult` | `cucumber_analysis_node` | dashboard |
| `/cucumber/grade_result` | `GradeResult` | `cucumber_analysis_node` | `sort_controller`, dashboard |
| `/cucumber/scan_enable` | `Bool` | `sort_controller` | seg, analysis, dashboard |
| `/cucumber/vis_frame` | `Image` (bgr8) | `cucumber_seg_node` | dashboard |
| `/cucumber/depth/vis_frame` | `Image` (bgr8) | `cucumber_depth_node` | debug/RViz |
| `/cucumber/system_ready` | `Bool` (latched) | `system_ready` | arm/home/controller/hardware |

All cucumber messages share `instance_id = "{stamp.sec}_{stamp.nanosec}"`.
That ID is the **correlation key** used by analysis and the dashboard to join
per-cucumber results.

---

## 3. `cucumber_seg_node`

**Package:** `cucumber_perception`
**Executable:** `ros2 run cucumber_perception cucumber_seg_node`
**Code:** `cucumber_seg_node.py`

### Role

Turns a continuous colour stream into **one detection per inference cycle**.
YOLOv11-seg may find several cucumbers; this node keeps only the
highest-confidence one, because the rest of the pipeline assumes one cucumber
per pick cycle.

### Inputs

- `/camera/color/image_raw`
- `/cucumber/scan_enable` — when `false`, inference is skipped
- `/cucumber/grade_result` — optional pause timer (`pause_after_grade_s`)

### Outputs

- `/cucumber/detections` — one `CucumberDetection`
- `/cucumber/vis_frame` — optional annotated image (off by default)

### Internal flow

1. Throttle to `process_rate_hz`.
2. Convert image with `cv_bridge`.
3. Run YOLO with `imgsz`, `conf`, `iou`, `retina_masks`.
4. Keep the highest-confidence instance.
5. Upscale its mask to full image resolution.
6. Clean the mask with Module 1's `clean_mask`.
7. Crop the tight mask extent (+ `roi_pad`); this becomes the ROI.
8. Store the mask in the ROI alpha channel.
9. Compute `centroid_x/y`, `mask_area`, and the bbox.
10. Publish.

If nothing is detected, **nothing is published**.

### Code — detection and best-instance selection

```python
# cucumber_seg_node.py
if not self._scan_enabled:
    return

results = self._model.predict(
    source=frame,
    imgsz=self._imgsz,
    conf=self._conf,
    iou=self._iou,
    retina_masks=self._retina_masks,
)

detections = self._extract_detections(result, frame, msg.header)
if detections is None:
    return

best_idx = int(np.argmax(detections["conf"]))
detection = self._build_detection(
    detections, best_idx, frame, result, msg.header
)
if detection is not None:
    self._det_pub.publish(detection)
```

### Code — mask, ROI, centroid

```python
# cucumber_seg_node.py
mask_bool = mask_small > 0.5
if self._clean_mask is not None:
    mask_bool = self._clean_mask(mask_bool)

ys, xs = np.nonzero(mask_bool)
bx1 = max(0, int(xs.min()) - pad)
bx2 = min(w, int(xs.max()) + 1 + pad)
by1 = max(0, int(ys.min()) - pad)
by2 = min(h, int(ys.max()) + 1 + pad)

out.centroid_x = float(xs.mean())
out.centroid_y = float(ys.mean())
out.mask_area = int(xs.size)

roi_bgra = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2BGRA)
roi_bgra[:, :, 3] = crop_mask        # alpha channel = mask
out.roi_bgra = roi_bgra.reshape(-1).tobytes()
```

### Design points

- **Single instance:** downstream nodes never receive a list.
- **Mask, not bounding box:** the ROI is cropped to the mask extent, so the
  alpha channel carries the exact cucumber shape.
- **Centroid computed once:** avoids recomputing from pixels downstream.
- **Scan latch:** during SORTING the controller sends `scan_enable=false`, so
  YOLO does not see the moving arm or re-detect the same cucumber.

---

## 4. `cucumber_depth_node`

**Package:** `cucumber_perception`
**Executable:** `ros2 run cucumber_perception cucumber_depth_node`
**Code:** `cucumber_depth_node.py`

### Role

Converts the 2D detection into a 3D point in the arm's `base_link` frame.

### Inputs

- `/cucumber/detections`
- `/camera/depth/image_raw` (`16UC1` mm or `32FC1` m)
- `/camera/color/camera_info` — intrinsics
- `/camera/color/image_raw` — only for the debug overlay

### Outputs

- `/cucumber/depth_result` — `Depth3DResult`
- `/cucumber/depth/vis_frame` — optional debug view

### Internal flow

1. Read `fx, fy, cx, cy` from `CameraInfo`.
2. Reconstruct the mask pixels in full-image coordinates.
3. Pool depth over the mask and take the median.
4. Back-project the centroid with the pinhole model.
5. Transform the point through TF into `base_link`.
6. Estimate grasp yaw from the mask major axis.
7. Publish.

### Depth formulas

```text
Z = median depth over the mask
X = (u - cx) * Z / fx
Y = (v - cy) * Z / fy
```

`u, v` are the mask centroid in full-image pixels. `Z` is the median, while
`X` and `Y` use the centroid pixel — a deliberate robust estimate.

### Code — masked median depth

```python
# cucumber_depth_node.py
scale = 1.0 if self._depth_encoding == "32FC1" else self._depth_scale

d = depth[gy, gx].astype(np.float32) * scale
valid = (d > self._min_depth) & (d < self._max_depth)

if not np.any(valid):
    self.get_logger().warn("No valid depth over the mask; skipping.")
    return

z = float(np.median(d[valid]))
```

### Code — back-projection and TF

```python
# camera optical frame
x = (u - self._cx) * z / self._fx
y = (v - self._cy) * z / self._fy

# transform camera_color_optical_frame -> base_link
transform = self._tf_buffer.lookup_transform(
    self._target_frame,
    self._camera_frame,
    header.stamp,
    timeout=Duration(seconds=self._tf_timeout),
)
out = do_transform_point(point_stamped, transform)
```

### Code — grasp yaw (PCA major axis)

```python
# cucumber_depth_node.py
pts = np.column_stack([xs, ys]).astype(np.float32)
pts -= pts.mean(axis=0, keepdims=True)
cov = np.cov(pts.T)
eigvals, eigvecs = np.linalg.eigh(cov)
vx, vy = eigvecs[:, int(np.argmax(eigvals))]
angle = math.atan2(vy, vx)

if angle > math.pi / 2:
    angle -= math.pi
elif angle < -math.pi / 2:
    angle += math.pi
```

### Failure behavior

| Condition | Result |
|---|---|
| No `camera_info` yet | skip, log |
| No depth frame yet | skip, log |
| No valid depth in mask | publish nothing |
| TF lookup fails | retry latest; then camera-frame fallback |
| Camera-frame fallback used | analysis rejects it as a grasp target |
| Mask empty | publish nothing |

---

## 5. `cucumber_analysis_node`

**Package:** `cucumber_perception`
**Executable:** `ros2 run cucumber_perception cucumber_analysis_node`
**Code:** `cucumber_analysis_node.py`

### Role

Decides **when** a detection is stable enough to grade, runs the Module 1
graders, fuses them into an A/B/C grade, and attaches the depth-based grasp
target.

### Inputs

- `/cucumber/detections`
- `/cucumber/depth_result`
- `/cucumber/scan_enable`

### Outputs

- `/cucumber/curvature_result`
- `/cucumber/colour_result`
- `/cucumber/defect_result`
- `/cucumber/grade_result`

### Internal flow

```
DETECT → STABILIZE → FREEZE ROI → ANALYZE → GRADE → LATCH
```

1. `StabilityGate.update()` requires `settle_frames` consecutive still frames.
2. On settle, parse the ROI from the detection.
3. Run curvature, colour, and defect analyses.
4. Fuse into a grade with `assign_grade()`.
5. Publish the three intermediate results.
6. Publish `GradeResult` with `pick_xyz` if a fresh depth point exists.
7. Set `_latched = True` and reset the gate.

### The stability gate

```python
# stability.py
if self._prev is None:
    self._prev = (centroid, area)
    self._count = 1
    self._track_start = now
    return False

disp = math.hypot(centroid[0] - prev_centroid[0],
                  centroid[1] - prev_centroid[1])
area_frac = abs(area - prev_area) / max(prev_area, 1)

if disp <= self.eps_centroid_px and area_frac <= self.eps_area_frac:
    self._count += 1
else:
    self._count = 1

if self._count >= self.required_frames:
    return True
if (now - self._track_start) >= self.timeout_s:
    return True
return False
```

Defaults: `settle_frames=5`, centroid epsilon `5 px`, area epsilon `5%`,
timeout `3 s`.

### Code — settle, analyse once, latch

```python
# cucumber_analysis_node.py
if not self._scan_enabled or self._latched:
    return

centroid, area, roi = parsed
settled = self._gate.update(centroid, area, now)
if not settled:
    return

self._run_analysis(msg, roi)
self._gate.reset()
self._latched = True     # ignore the same cucumber until it leaves
```

### Code — grade fusion and intermediate results

```python
curv_metrics = self._analyze_mask(crop_mask, roi_bgr=crop_bgr)
color         = self._grade_cucumber(np.ascontiguousarray(roi))
defects       = self._analyze_defects(crop_bgr, crop_mask, model)

grade, flags = self._assign_grade(
    curv_metrics.category, color["grade"], defects["category"], conf
)

self._publish_curvature(...)
self._publish_colour(...)
self._publish_defect(...)
self._publish_grade(...)
```

### Code — grasp fusion

```python
# cucumber_analysis_node.py
def _fresh_grasp(self):
    d = self._last_depth
    if d is None:
        return None
    if (time.monotonic() - d["t"]) > self._grasp_max_age_s:
        return None                      # stale depth (default 0.5 s)
    if self._grasp_frame and d["frame"] != self._grasp_frame:
        return None                      # must be base_link
    if abs(d["x"]) < 1e-9 and abs(d["y"]) < 1e-9 and abs(d["z"]) < 1e-9:
        return None                      # unresolved point
    return d


grasp = self._fresh_grasp()
if grasp is not None:
    out.pick_xyz.x = grasp["x"]
    out.pick_xyz.y = grasp["y"]
    out.pick_xyz.z = grasp["z"]
    out.pick_angle_rad = grasp["tilt"]
else:
    out.pick_xyz.x = out.pick_xyz.y = out.pick_xyz.z = 0.0
    out.flags.append("no_grasp")
```

### Re-arm

After a grade, the node stays latched until the cucumber has been absent for
`rearm_gap_s` (default `1.0 s`):

```python
if self._latched and gap > self._rearm_gap_s:
    self._latched = False
    self._gate.reset()
    self.get_logger().info("Re-armed; waiting for the next cucumber.")
```

### Fault tolerance

- Missing curvature/colour/defect library → that criterion becomes `UNKNOWN`.
- Grading then adds `incomplete_analysis` instead of crashing.
- Missing depth → `pick_xyz=0` + `no_grasp`.
- Heavy analysis is warmed up in a background thread at startup.

---

## 6. `sort_controller`

**Package:** `cucumber_control`
**Executable:** `ros2 run cucumber_control sort_controller`
**Code:** `sort_controller.py`

### Role

The only node allowed to command the arm. It consumes a `GradeResult`, applies
a safety gate, and runs the pick/sort sequence through `MoveItInterface`.

### Inputs

- `/cucumber/grade_result`
- `/cucumber/system_ready`
- MoveIt `/move_action`
- gripper `/gripper_group_controller/follow_joint_trajectory`

### Outputs

- MoveGroup goals (arm)
- FollowJointTrajectory goals (gripper)
- `/cucumber/scan_enable`

### FSM

```
INIT
  │  wait system_ready
  │  wait MoveIt + gripper servers
  │  arm_to("scanning")
  ▼
SCANNING
  │  scan_enable = true
  │  wait for a valid GradeResult
  ▼
SORTING
  │  scan_enable = false
  │  open → pre-grasp → grasp → close → lift → bin → open
  ▼
SCANNING (arm_to("scanning"))
```

### Safety gate

```python
# pose_utils.py
if "no_grasp" in (flags or []):
    return False, "no_grasp"
if confidence < conf_floor:
    return False, "low_confidence"
if grade_to_bin(grade) is None:
    return False, "unknown_grade"
if not is_valid_pick(x, y, z):
    return False, "invalid_pick"
return True, ""
```

A grade is ignored if it has `no_grasp`, confidence below `0.5`, a grade other
than A/B/C, or a zero/non-finite pick point.

### Code — accept a grade

```python
# sort_controller.py
def _take_grade(self):
    msg = self._grade
    if msg is None:
        return None
    self._grade = None

    p = msg.pick_xyz
    ok, reason = actionable_grade(
        msg.grade, float(msg.confidence), msg.flags,
        p.x, p.y, p.z, self._conf_floor,
    )
    if not ok:
        self.get_logger().warn(f"Ignoring grade ({reason}); not moving.")
        return None
    return msg
```

### Code — the sort sequence

```python
# sort_controller.py
p = grade.pick_xyz
x, y = float(p.x), float(p.y)
z = clamp_z(float(p.z), self._tray_z, self._tray_z_tol)
yaw = float(grade.pick_angle_rad)
sort_pose = f"sort_to_bin_{grade.grade.strip().lower()}"

steps = [
    ("open gripper",  lambda: self._iface.gripper(self._gripper_open)),
    ("pre-grasp",     lambda: self._go(x, y, z + self._approach, yaw, "pre-grasp")),
    ("grasp",         lambda: self._go(x, y, z + self._grasp_offset, yaw, "grasp")),
    ("close gripper", lambda: self._iface.gripper_to([self._gripper_close_rad])),
    ("lift",          lambda: self._go(x, y, z + self._lift, yaw, "lift")),
    ("sort to bin",   lambda: self._iface.arm_to(sort_pose)),
    ("open gripper",  lambda: self._iface.gripper(self._gripper_open)),
]

for label, action in steps:
    if self._stop.is_set():
        return False
    if not action():
        self.get_logger().error(f"Sort aborted at: {label}")
        return False
return True
```

### Scan latch

```python
self.set_scan(False)   # entering SORTING
...
self.set_scan(True)    # back to SCANNING
```

While the arm moves, the seg and analysis nodes are muted, so the arm's own
motion cannot trigger another grade.

---

## 7. `moveit_interface`

**Package:** `cucumber_control`
**Code:** `moveit_interface.py`
**Important:** this is **not a ROS node**. It is a helper class that wraps the
`sort_controller` node and creates action clients on it.

### Role

Provides three motion primitives:

| Method | Mechanism | Used for |
|---|---|---|
| `plan_to_pose` | MoveIt IK (`PositionConstraint` + `OrientationConstraint`) | pre-grasp, grasp, lift |
| `arm_to` / `plan_to_joints` | MoveIt joint constraints | scanning, rest, bin poses |
| `gripper` / `gripper_to` | direct `FollowJointTrajectory` | open/close |

### Action clients

```python
self._move = ActionClient(node, MoveGroup, "/move_action")
self._gripper = ActionClient(
    node,
    FollowJointTrajectory,
    "/gripper_group_controller/follow_joint_trajectory",
)
```

### `plan_to_pose` — Cartesian IK

```python
req.group_name = "arm_group"
req.num_planning_attempts = 10
req.allowed_planning_time = 5.0
req.max_velocity_scaling_factor = 0.3
req.max_acceleration_scaling_factor = 0.3
```

Position constraint: end effector `tcp_link` inside a **1 cm sphere** around
the target.

```python
pc.link_name = "tcp_link"
sphere.type = SolidPrimitive.SPHERE
sphere.dimensions = [pos_tol]        # 0.01 m
bv.primitive_poses = [target_pose]
```

Orientation constraint: keep the gripper pointing down, rotated by
`pick_angle_rad`.

```python
oc.orientation = target_pose.orientation
oc.absolute_x_axis_tolerance = 0.1
oc.absolute_y_axis_tolerance = 0.1
oc.absolute_z_axis_tolerance = 0.1
```

### `arm_to` — named joint poses

```python
ARM_POSES = {
    "rest":          [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "scanning":      [0.0, 1.0821, -1.2043, -1.1345, 0.0, 0.0],
    "sort_to_bin_a": [0.7330, 1.6232, -1.1694, 0.1920, -0.3491, -0.0698],
    "sort_to_bin_b": [0.4712, 2.3736, -2.2166, -0.3316, -0.3142, -0.1571],
    "sort_to_bin_c": [-0.5000, 1.6232, -1.1694, 0.1920, 0.3491, 0.0698],
}
```

`arm_to(name)` expands to `plan_to_joints(ARM_JOINTS, ARM_POSES[name])` with
±0.01 rad tolerance.

### Gripper

```python
GRIPPER_JOINTS = ["right_gripper_joint"]

GRIPPER_POSES = {
    "open":         [0.7],
    "partial_open": [0.35],
    "close":        [0.0],
}
```

The grasp closure is an explicit angle (`gripper_close_rad`, default `0.3`) so
it can be tuned to cucumber diameter.

### Execution

All methods are **blocking**: `rclpy.spin_until_future_complete()` is used until
the action finishes. `plan_to_pose` sends a `MoveGroup` goal with
`plan_only=False`, `replan=True`, and checks for
`MoveItErrorCodes.SUCCESS == 1`.

### End-to-end motion chain

```
sort_controller
  → MoveGroup action (/move_action)
  → move_group
  → arm_group_controller / gripper_group_controller
  → /joint_states
  → robot_arm_controller (hardware bridge)
  → bus servos
```

---

## 8. `dashboard_bridge`

**Package:** `cucumber_telemetry`
**Executable:** `ros2 run cucumber_telemetry dashboard_bridge`
**Code:** `dashboard_bridge.py`

### Role

Bridges ROS topics to the laptop dashboard, which speaks HTTP + WebSocket, not
ROS. It is an **observer**: it never publishes control commands and never
blocks the sort pipeline.

### Inputs

- `/cucumber/vis_frame`
- `/cucumber/detections`
- `/cucumber/curvature_result`
- `/cucumber/colour_result`
- `/cucumber/defect_result`
- `/cucumber/grade_result`
- `/cucumber/scan_enable`

### Outputs

REST:

| Endpoint | Purpose |
|---|---|
| `GET /health` | record/client/arm status |
| `GET /records` | newest-first history |
| `GET /records/{id}` | one record |
| `GET /settings/thresholds` | read Module 1 thresholds |
| `PUT /settings/thresholds` | persist thresholds to `Module_1/config.yaml` |
| `GET /media/live.jpg` | latest raw camera frame |
| `GET /media/records/{id}/{kind}` | record image BLOB from SQLite |

WebSocket:

- `/live` → events `connect`, `arm`, `frame`, `grade`

### Internal flow

1. Subscribes to all grading topics.
2. Buffers curvature/colour/defect results **by `instance_id`**.
3. On `GradeResult`, looks up the matching sub-results.
4. Assembles a `CucumberRecord` with `build_record()`.
5. Encodes the frame and reads the Module 1 analysis PNGs.
6. Persists the record and image BLOBs in SQLite (`cucumber.db`).
7. Pushes the record to all connected dashboards.
8. `GET /records` returns the newest `history_max` rows from SQLite.

### Code — correlate sub-results and build a record

```python
# dashboard_bridge.py
def _on_grade(self, msg):
    iid = str(msg.instance_id)

    with self._lock:
        curvature = self._curv.get(iid)
        colour = self._colour.get(iid)
        defects = self._defect.get(iid)
        frame = self._latest_frame

        self._counter += 1
        record_id = f"{self._id_prefix}_{self._counter:04d}"

    pick = {
        "x": float(msg.pick_xyz.x),
        "y": float(msg.pick_xyz.y),
        "z": float(msg.pick_xyz.z),
        "angle_rad": float(msg.pick_angle_rad),
    }

    record = build_record(
        record_id=record_id,
        timestamp=iso_from_stamp(stamp.sec, stamp.nanosec),
        grade=msg.grade,
        confidence=msg.confidence,
        flags=msg.flags,
        curvature=curvature,
        colour=colour,
        defects=defects,
        pick=pick,
        arm_status=ARM_GRADING,
        images=self._build_images(iid, record_id, frame),
    )

    self._records[record_id] = record
    self._broadcast({"type": "grade", "record": record})
```

### Code — derive arm status without touching the controller

```python
def _on_scan(self, msg: Bool) -> None:
    self._set_arm(ARM_IDLE if msg.data else ARM_SORTING)

def _on_grade(self, msg: GradeResult) -> None:
    ...
    self._set_arm(ARM_GRADING)
```

Status logic:

| Observation | Dashboard status |
|---|---|
| `scan_enable=true` | `IDLE` |
| `scan_enable=false` | `SORTING` |
| new `GradeResult` received | `GRADING` |

### Code — REST + WebSocket

```python
@app.get("/records")
def list_records():
    with self._lock:
        return list(reversed(self._records.values()))

@app.get("/media/live.jpg")
def live_frame():
    ...
    return Response(content=jpeg, media_type="image/jpeg")

@app.websocket("/live")
async def live(ws: WebSocket):
    await ws.accept()
    ...
    await ws.send_json({"type": "arm", "status": status})
    await ws.send_json({"type": "grade", "record": latest})
```

### Threading model

- ROS callbacks run in a `MultiThreadedExecutor`.
- FastAPI/uvicorn run in daemon background threads.
- WebSocket sends are scheduled with
  `asyncio.run_coroutine_threadsafe()`.
- ROS callbacks only touch in-process state; they never wait on the network.

### Why it cannot break sorting

- No publishers to any control topic.
- If the laptop is absent, records are still built and buffered.
- `dashboard_bridge` is optional in the launch; the sort loop works without it.

---

## 9. How the six work together

### Normal pick cycle

```text
1. seg_node     detects cucumber, publishes detection
2. depth_node   back-projects it, publishes depth_result
3. analysis     sees 5 still detections, grades once, publishes GradeResult
4. sort_ctrl    validates grade, sets scan_enable=false
5. sort_ctrl    grips, lifts, moves to bin, releases
6. sort_ctrl    returns to scan pose, sets scan_enable=true
7. dashboard    observes grade + frames, updates UI
```

### Who owns what

| Concern | Owner |
|---|---|
| Single-instance detection | `cucumber_seg_node` |
| 3D pick point + yaw | `cucumber_depth_node` |
| Stability / grade / grasp freshness | `cucumber_analysis_node` |
| Motion safety + sequence | `sort_controller` |
| Planning + execution | `moveit_interface` |
| Visualization + history | `dashboard_bridge` |

### The `instance_id` contract

`cucumber_seg_node` creates the ID from the image stamp. The same ID flows
through `Depth3DResult`, `CurvatureResult`, `ColourResult`, `DefectResult`, and
`GradeResult`. `cucumber_analysis_node` uses it to keep the grade tied to the
detection, and `dashboard_bridge` uses it to join all sub-results into one
record.

### The scan latch contract

```
sort_controller  ── /cucumber/scan_enable ──▶  cucumber_seg_node
                                            └─▶ cucumber_analysis_node
                                            └─▶ dashboard_bridge (status)
```

- `true` = SCANNING, perception active.
- `false` = SORTING, perception muted and latch state cleared.

This is the handshake that prevents the arm from grading or picking the same
cucumber twice.

### Startup ordering

1. Camera, perception, MoveIt, `arm_home` start.
2. `system_ready` waits for all required publishers/frames/servers.
3. It publishes latched `/cucumber/system_ready=true`.
4. `arm_home` moves to `scanning`.
5. `sort_controller` starts its FSM and waits for a grade.

No motion happens before `system_ready` is true.

---

## 10. Failure isolation

| Failure | Effect on sort loop |
|---|---|
| Seg node stops publishing | no grade → arm stays in SCANNING |
| Depth node cannot resolve depth | `no_grasp` → arm does not move |
| TF broken | depth falls back to camera frame → analysis rejects → no motion |
| Analysis library missing | criterion `UNKNOWN`; grade may still publish with `incomplete_analysis` |
| Grade confidence below floor | `sort_controller` ignores it |
| MoveIt planning fails | sort aborts, returns to scan pose |
| Gripper JTC fails | sort aborts, returns to scan pose |
| Dashboard bridge down | **no effect** on sorting |

---

## 11. Quick reference

| Node | Key function | Key output |
|---|---|---|
| `cucumber_seg_node` | YOLO + mask cleaning | `CucumberDetection` |
| `cucumber_depth_node` | median depth + pinhole + TF | `Depth3DResult` |
| `cucumber_analysis_node` | stability + grading + grasp fusion | `GradeResult` |
| `sort_controller` | safety gate + FSM | arm/gripper goals, `scan_enable` |
| `moveit_interface` | IK/joint planning + JTC | MotionPlanRequest / JointTrajectory |
| `dashboard_bridge` | topic aggregation | REST + WebSocket records |
