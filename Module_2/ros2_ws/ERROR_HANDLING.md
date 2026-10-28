# Error Handling — Cucumber Grading ROS 2 Stack

Reference for how every failure mode is handled across the Module 2 system.
Line references are relative to `Module_2/ros2_ws/`.

Guiding principle: **fail safe, not fast.** A missing, stale, low-confidence or
physically invalid result never causes arm motion. Readiness/health checks are
observation-only — nothing outside this repository is modified.

Layers covered:

1. [Startup readiness gating](#1-startup-readiness-gating)
2. [Server / action availability](#2-server--action-availability)
3. [Action failures & timeouts](#3-action-failures--timeouts)
4. [Sort-sequence abort / stop](#4-sort-sequence-abort--stop)
5. [Grade safety gate](#5-grade-safety-gate)
6. [Perception input validation & graceful degradation](#6-perception-input-validation--graceful-degradation)
7. [Telemetry bridge](#7-telemetry-bridge)
8. [Launch-level optional dependencies](#8-launch-level-optional-dependencies)
9. [Shutdown / signal handling](#9-shutdown--signal-handling)
10. [Pure helper validation](#10-pure-helper-validation)
11. [Gaps & observations](#11-gaps--observations)

## 1. Startup readiness gating

No controller, homing move or hardware bridge runs until every required
subsystem is up.

| Location | Handling |
|---|---|
| `src/cucumber_control/cucumber_control/system_ready.py:193-241` | Readiness is observation-only; if any required component is missing it does **not** publish `true` and logs the missing list every `progress_every_s`. |
| `src/cucumber_control/cucumber_control/system_ready.py:252-257` | After `timeout_s` still not ready → logs **error** listing missing items (does not crash). |
| `src/cucumber_control/cucumber_control/system_ready.py:154-163` | `tf2_ros` import fails → warn, disables the TF check (`_require_tf=False`) instead of crashing. |
| `src/cucumber_control/cucumber_control/system_ready.py:304-314` | `--wait-only` gate: ready → `rc=0`; timeout → error + `rc=1`. |
| `src/cucumber_control/cucumber_control/sort_controller.py:158-199` | Block on `/cucumber/system_ready`. Timeout → error + FSM aborts to idle. **Fallback:** no publisher on the ready topic for `ready_grace_s` → warn and proceed "ungated" (wait for MoveIt directly). |
| `src/cucumber_control/cucumber_control/arm_home.py:136-177` | Same blocking gate; timeout → error, arm does not move. Ungated fallback as above. |
| `src/cucumber_control/cucumber_control/demo_controller.py:149-186` | Same gate; timeout → error + idle; ungated fallback waits for JTC servers. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:155-192` | Same gate; timeout → error + idle; ungated fallback waits for JTC servers. |
| `src/cucumber_bringup/launch/hardware.launch.py:44-58,128-141` | The servo bridge starts **only if** the readiness gate process exits `rc==0`; otherwise `LogInfo` and the bridge is NOT started. |
| `src/cucumber_bringup/launch/module1_only.launch.py:210,265` | `arm_home` and `sort_controller` self-gate on readiness before any motion. |

Blocking gate with an "ungated" fallback (same shape in `sort_controller`,
`arm_home`, `demo_controller`, `autonomous_controller`):

```python
# sort_controller.py — _wait_ready()
while rclpy.ok() and not self._stop.is_set():
    rclpy.spin_once(self, timeout_sec=0.1)
    if self._ready:
        return True
    if self.count_publishers(self._ready_topic) == 0:      # no coordinator at all
        if no_pub_since is None:
            no_pub_since = now
        elif now - no_pub_since >= self._ready_grace:
            self.get_logger().warn("...; proceeding ungated (waiting for MoveIt).")
            return True
    if now >= deadline:
        self.get_logger().error("system_ready not received within ...s.")
        return False
```

## 2. Server / action availability

| Location | Handling |
|---|---|
| `src/cucumber_control/cucumber_control/moveit_interface.py:90-103` | `/move_action` or gripper JTC unavailable after timeout → error + `False`. |
| `src/cucumber_control/cucumber_control/sort_controller.py:261-263` | Servers unavailable → error, controller goes idle (returns from `run`). |
| `src/cucumber_control/cucumber_control/demo_controller.py:269-274` | Arm/gripper JTC unavailable → error + idle. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:293-298` | Arm/gripper JTC unavailable → error + idle. |
| `src/cucumber_control/cucumber_control/arm_home.py:182-184` | MoveIt unavailable → error + `False`. |
| `src/cucumber_control/cucumber_control/arm_home.py:230-232` | Shutdown JTC arm controller unavailable → **fallback** to `move_via_moveit`. |
| `src/cucumber_control/cucumber_control/arm_home.py:270-272` | Gripper controller unavailable → warn + skip. |

```python
# moveit_interface.py — wait_for_servers()
if not self._move.wait_for_server(timeout_sec=timeout):
    self._node.get_logger().error("MoveIt /move_action unavailable ...")
    return False
if not self._gripper.wait_for_server(timeout_sec=timeout):
    self._node.get_logger().error("Gripper JTC unavailable ...")
    return False
return True
```

## 3. Action failures & timeouts

| Location | Handling |
|---|---|
| `src/cucumber_control/cucumber_control/moveit_interface.py:265-284` | MoveIt goal rejected → error + `False`; result timeout → `cancel_goal_async` + error; non-SUCCESS error code → error + `False`. |
| `src/cucumber_control/cucumber_control/moveit_interface.py:234-251` | Gripper goal rejected / timeout (cancel) / non-SUCCESS code → error + `False`. |
| `src/cucumber_control/cucumber_control/moveit_interface.py:210-214` | Unknown gripper state name → error + `False`. |
| `src/cucumber_control/cucumber_control/arm_home.py:210-225` | MoveIt rejected / timed out (cancel) / error code → error + `False`. |
| `src/cucumber_control/cucumber_control/arm_home.py:246-261` | JTC arm: rejected / timeout (cancel) / non-SUCCESS → warn + `False`. |
| `src/cucumber_control/cucumber_control/arm_home.py:286-302` | JTC gripper: rejected / timeout (cancel) / non-SUCCESS → warn + `False`. |
| `src/cucumber_control/cucumber_control/arm_home.py:264-267` | Unknown gripper pose → warn + `False`. |
| `src/cucumber_control/cucumber_control/demo_controller.py:206-225` | JTC goal rejected → error + `False`; result timeout → cancel + error; non-SUCCESS code → `False`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:212-231` | Same JTC handling as demo. |
| `src/cucumber_control/cucumber_control/demo_controller.py:227-230` | Unknown pose → error + `False`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:238-243` | Unknown pose → error + `False`. |

All action sends guard `handle is None or not handle.accepted` before waiting on
the result, and cancel the goal on result timeout to avoid orphaned execution.

```python
# moveit_interface.py — _send()
handle = send_future.result()
if handle is None or not handle.accepted:
    self._node.get_logger().error("MoveIt goal rejected")
    return False
result_future = handle.get_result_async()
rclpy.spin_until_future_complete(self._node, result_future)
if not result_future.done():
    handle.cancel_goal_async()
    self._node.get_logger().error("MoveIt result timed out")
    return False
code = result_future.result().result.error_code.val
return code == _MOVEIT_SUCCESS            # error code -> logged, False
```

## 4. Sort-sequence abort / stop

| Location | Handling |
|---|---|
| `src/cucumber_control/cucumber_control/sort_controller.py:336-342` | Stop requested mid-sort → warn + abort; **any step fails → error `Sort aborted at: <label>`** + return `False` (the FSM then returns to the scan pose). |
| `src/cucumber_control/cucumber_control/demo_controller.py:317-323` | Stop mid-sort → warn + abort; step failure → error + `False`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:352-358` | Stop mid-sort → warn + abort; step failure → error + `False`. |
| `src/cucumber_control/cucumber_control/sort_controller.py:287-301` | Grade-wait timeout (`wait_grade_timeout_s`, default 0 = forever) → warn, returns `None` → break FSM → `STOPPED`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:260-268` | IK non-convergence → error + `None`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:332-336` | Any IK failure → error `IK failed; skipping this sort cycle` + `False`. |

```python
# sort_controller.py — sort()
for label, action in steps:
    if self._stop.is_set():
        self.get_logger().warn("Stop requested mid-sort; aborting.")
        return False
    if not action():
        self.get_logger().error(f"Sort aborted at: {label}")
        return False
```

## 5. Grade safety gate

A grade is only acted on if it is a valid, confident, physically actionable
grasp. This is the core "no grade result = no motion" rule.

| Location | Handling |
|---|---|
| `src/cucumber_control/cucumber_control/pose_utils.py:61-84` | `actionable_grade` rejects: `no_grasp` flag, `confidence < floor` (`low_confidence`), unknown grade (`unknown_grade`), zero/non-finite pick (`invalid_pick`). |
| `src/cucumber_control/cucumber_control/pose_utils.py:49-53` | `is_valid_pick` rejects all-zero / NaN / Inf points (placeholder grasp). |
| `src/cucumber_control/cucumber_control/pose_utils.py:56-58` | `clamp_z` clamps a noisy pick height to `tray_z ± tol`. |
| `src/cucumber_control/cucumber_control/sort_controller.py:207-221` | Invalid grade is **consumed** (cleared), warn `Ignoring grade (<reason>); not moving.`, returns `None`. |
| `src/cucumber_control/cucumber_control/demo_controller.py:247-261` | Unknown grade or low confidence → warn + `None`. |
| `src/cucumber_control/cucumber_control/autonomous_controller.py:272-285` | Uses `actionable_grade`; invalid → warn + `None`. |

Note: `sort_controller._on_grade` stores the raw message; validity is checked
only when consumed by `_take_grade`, so a rejected grade cannot re-trigger a
motion.

```python
# pose_utils.py — actionable_grade()
if "no_grasp" in (flags or []):
    return False, "no_grasp"
if confidence < conf_floor:
    return False, "low_confidence"
if grade_to_bin(grade) is None:
    return False, "unknown_grade"
if not is_valid_pick(x, y, z):
    return False, "invalid_pick"
return True, ""

# pose_utils.py — is_valid_pick() (placeholder-grasp guard)
if not all(math.isfinite(v) for v in (x, y, z)):
    return False
return not (abs(x) < eps and abs(y) < eps and abs(z) < eps)
```

## 6. Perception input validation & graceful degradation

### `cucumber_seg_node.py` (`src/cucumber_perception/cucumber_perception/`)

- `:101-108` No resolvable YOLO weights → `raise RuntimeError` (fatal startup abort).
- `:91-99` `mask_utils.clean_mask` import fails → warn, falls back to the raw mask.
- `:166-170` cv_bridge conversion failure → warn + skip the frame.
- `:172-184` YOLO inference exception → **error** + skip frame (non-fatal; node keeps running).
- `:202-210` No masks/boxes → returns `None` (no detection published).
- `:231-234` Empty mask after cleaning → warn + no detection.
- `:288-300` `main` catches `KeyboardInterrupt`/`ExternalShutdownException`; cleans up in `finally`.

```python
# cucumber_seg_node.py — _on_image()
try:
    frame = self._bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
except Exception as exc:
    self.get_logger().warn(f"cv_bridge conversion failed: {exc}")
    return
try:
    results = self._model.predict(source=frame, ...)
except Exception as exc:
    self.get_logger().error(f"YOLO inference failed: {exc}")   # non-fatal
    return
```

### `cucumber_depth_node.py` (`src/cucumber_perception/cucumber_perception/`)

- `:163-170` Depth / colour conversion failure → warn.
- `:174-180` No `camera_info` yet / no depth frame yet → warn + skip.
- `:182-195` Bad message dimensions / malformed ROI → silent `return` (defensive guards).
- `:212-217` No valid depth over the mask → warn + skip.
- `:258-280` TF lookup fails → retry at the latest stamp; still fails → warn **once**; falls back to the camera-frame point (`fallback_to_camera_frame`) or `(0,0,0)`.
- `:204-208` Registered depth size mismatch → nearest-neighbour resize safety net.
- `:385-394` `cv2.imshow` unavailable → warn once.
- `:396-402` `destroy_node` guards `cv2.destroyAllWindows`.

```python
# cucumber_depth_node.py — _resolve_point()
try:
    transform = self._tf_buffer.lookup_transform(
        self._target_frame, self._camera_frame, header.stamp, ...)
except (tf2_ros.LookupException, tf2_ros.ConnectivityException,
        tf2_ros.ExtrapolationException):
    try:
        transform = self._tf_buffer.lookup_transform(..., Time(), ...)  # retry latest
    except Exception as exc:
        if not self._tf_error_logged:
            self.get_logger().warn(f"No TF ... ({exc}); publishing camera-frame point.")
            self._tf_error_logged = True
        if self._fallback_camera:
            return x, y, z, self._camera_frame
        return 0.0, 0.0, 0.0, self._camera_frame
```

### `cucumber_analysis_node.py` (`src/cucumber_perception/cucumber_perception/`)

- `:424-435` `_import_attr` — optional Module 1 modules/deps missing → warn; that criterion is reported `UNKNOWN` and the node still runs.
- `:166-169` `grading.py` unimportable → `raise RuntimeError` (fatal startup abort).
- `:149-154` Headless matplotlib (`Agg`) guard before importing plotting code.
- `:437-455` `_parse` → `None` on non-positive dimensions/area → resets the settle counter.
- `:457-462` Settled detection carried no ROI → warn + skip.
- `:473-496` Curvature/colour unavailable or raises → warn, criterion set `UNKNOWN`.
- `:351-391` Defect model lazily loaded; load failure → warn + `UNKNOWN` + disables further attempts; non-blocking lock so a busy warm-up returns `None` instead of stalling the executor.
- `:393-420` Idle defect-model unload; `torch.cuda.empty_cache()` guarded.
- `:235-260` Background warm-up wrapped in try/except → warn `Analysis warm-up skipped`.
- `:556-616` `_save_outputs` "never raises": any failure warns and grading continues.
- `:317-331` `_fresh_grasp` rejects stale depth (`grasp_max_age_s`), wrong frame (`grasp_frame`), and all-zero points.
- `:664-679` No usable grasp → `pick_xyz = 0`, appends `no_grasp` flag, warns. This is what makes `sort_controller` refuse to move.
- `:303-315` `scan_enable` false → resets settle gate and latch cleanly.

```python
# cucumber_analysis_node.py — _publish_grade()
grasp = self._fresh_grasp()
if grasp is not None:
    out.pick_xyz.x, out.pick_xyz.y, out.pick_xyz.z = grasp["x"], grasp["y"], grasp["z"]
    out.pick_angle_rad = grasp["tilt"]
else:
    out.pick_xyz.x = out.pick_xyz.y = out.pick_xyz.z = 0.0   # no motion
    out.pick_angle_rad = 0.0
    out.flags.append("no_grasp")
    self.get_logger().warn("No usable grasp: ... -> GradeResult.pick_xyz=0 (no_grasp).")
```

## 7. Telemetry bridge

`src/cucumber_telemetry/cucumber_telemetry/`

| Location | Handling |
|---|---|
| `dashboard_bridge.py:77-86` | Public-IP probe `OSError` → `""` (later falls back to `localhost`). |
| `dashboard_bridge.py:89-111` | cv_bridge failure → manual decode; unsupported encoding → `None`. |
| `dashboard_bridge.py:246-249` | Repo root not found → warn, fall back to home-directory output paths. |
| `dashboard_bridge.py:379-380` | Snapshot write failure → warn; the record is still emitted. |
| `dashboard_bridge.py:439-445` | Threshold `PUT` save failure → error + HTTP 500. |
| `dashboard_bridge.py:509-514` | WebSocket disconnect / any exception → swallowed; client removed. |
| `dashboard_bridge.py:528-539` | Broadcast: a per-client send exception prunes that client. |
| `dashboard_bridge.py:560-564,573-575` | Shutdown sets `should_exit` and joins threads; `KeyboardInterrupt` caught. |
| `records.py:26-38` | `safe_number` coerces NaN/Inf/None → `0.0` (browser-safe JSON). |
| `thresholds.py:88,105-109,140` | Missing key / wrong type → keep defaults or skip; `load_thresholds` with a missing file → defaults. |

```python
# records.py — safe_number()  (keeps browser JSON valid)
try:
    f = float(value)
except (TypeError, ValueError):
    return float(default)
if not math.isfinite(f):          # NaN / Inf -> default
    return float(default)
return f

# dashboard_bridge.py — PUT /settings/thresholds
try:
    save_thresholds(self._config_path, payload)
except Exception as exc:
    self.get_logger().error(f"threshold save failed: {exc}")
    return Response(status_code=500)
```

## 8. Launch-level optional dependencies

Third-party or optional packages never abort the whole launch.

- `src/cucumber_bringup/launch/hardware.launch.py:65-80,84-98` — `ros_robot_controller` absent → `LogInfo` to source `cocoabot_ws`; launch continues.
- `src/cucumber_bringup/launch/hardware.launch.py:103-126` — readiness-gate executable missing → warn, start the bridge immediately.
- `src/cucumber_bringup/launch/module1_only.launch.py:168-176` — `cocoabot_moveit_config` missing → skip arm bringup, print guidance.
- `src/cucumber_bringup/launch/module1_only.launch.py:223-231` — `cucumber_control` missing → skip `sort_controller`/`system_ready`.
- `src/cucumber_bringup/launch/module1_only.launch.py:298-306` — `cucumber_telemetry` missing → skip `dashboard_bridge`.
- `src/cucumber_bringup/launch/demo.launch.py:97-106` — `cocoabot_moveit_config` missing → skip arm bringup.
- `src/cucumber_bringup/launch/autonomous.launch.py:91-100` — `cocoabot_moveit_config` missing → skip arm bringup.

```python
# hardware.launch.py — _bridge_on_ready() (gate exits non-zero => no bridge)
rc = getattr(event, "returncode", 1) if event is not None else 1
if rc == 0:
    return [LogInfo(msg="[hardware] system READY; starting robot_arm_controller."),
            bridge_node]
return [LogInfo(msg=f"[hardware] readiness gate failed (rc={rc}); "
                    "robot_arm_controller NOT started.")]

# module1_only.launch.py — optional package probe
try:
    cocoabot_share = get_package_share_directory("cocoabot_moveit_config")
    arm_available = True
except Exception:
    arm_available = False
    print("[module1_only] cocoabot_moveit_config not found; skipping arm bringup.")
```

## 9. Shutdown / signal handling

- `src/cucumber_control/cucumber_control/sort_controller.py:348-360` — `SignalHandlerOptions.NO`, custom SIGINT/SIGTERM set the stop event; `finally` destroys the node.
- `src/cucumber_control/cucumber_control/demo_controller.py:329-341` — same pattern.
- `src/cucumber_control/cucumber_control/autonomous_controller.py:364-376` — same pattern.
- `src/cucumber_control/cucumber_control/arm_home.py:306-340` — on stop, returns the arm to `stop_pose` and closes the gripper (shutdown motion), then destroys the node.
- `src/cucumber_control/cucumber_control/system_ready.py:319-337` — signal handler for the long-lived publisher.
- Perception nodes (`cucumber_seg_node.py:288-300`, `cucumber_depth_node.py:405-417`, `cucumber_analysis_node.py:683-695`) catch `ExternalShutdownException` (ROS 2 external kill) in addition to `KeyboardInterrupt`.

```python
# sort_controller.py — main()
rclpy.init(signal_handler_options=SignalHandlerOptions.NO)   # own handler
node = SortController()
stop = threading.Event()
for sig in (signal.SIGINT, signal.SIGTERM):
    signal.signal(sig, lambda *_: (stop.set(), node._stop.set()))
try:
    node.run()
finally:
    node.destroy_node()
    if rclpy.ok():
        rclpy.shutdown()
```

## 10. Pure helper validation

ROS-free helpers are unit-tested and validate their inputs:

- `src/cucumber_control/cucumber_control/pose_utils.py` — `is_valid_pick`, `clamp_z`, `actionable_grade`.
- `src/cucumber_perception/cucumber_perception/stability.py:30-31` — rejects `required_frames < 1`.
- `src/cucumber_control/cucumber_control/arm_ik.py:108-158` — `solve_ik` returns `(angles, ok)`; clips joints to `ARM_JOINT_LIMITS` each iteration and reports non-convergence rather than raising.
- `src/cucumber_telemetry/cucumber_telemetry/records.py` / `thresholds.py` — NaN/Inf/missing-value coercion (see §7).

```python
# stability.py — constructor guard
if required_frames < 1:
    raise ValueError("required_frames must be >= 1")

# arm_ik.py — solve_ik() converges or reports failure; never over-travels
q[variable] += step
np.clip(q, limits[:, 0], limits[:, 1], out=q)   # clamp to joint limits
...
return q, False                                  # ok=False -> caller skips sort
```

## 11. Gaps & observations

1. **No `ERROR` FSM state** — `records.ARM_ERROR` exists but is never used; on repeated `sort()`/MoveIt failures the controllers log and loop back to `SCANNING` with no back-off or retry cap.
2. **No global fault topic** — failures live only in logs; `dashboard_bridge` exposes just `/health` (records/clients/arm status), no error aggregation.
3. **`system_ready` never retracts** — it latches `true` and does not publish `false` if a subsystem dies after startup.
4. **Broad `except Exception`** (`# noqa: BLE001`) is used widely — robust but can mask bugs; several paths log only once to avoid log spam.
5. **Duplicated FSM logic** across `sort_controller` / `demo_controller` / `autonomous_controller` means error handling must be maintained in three places.
6. **Controller callbacks store raw grades** in `_on_grade`; validation happens only at consumption.
7. **`thresholds.render_config`** silently ignores keys not found in the file (no "key not applied" warning).
