# Module 2 — Week 1 Log

**Date:** 2026-09-30 · **Focus:** camera bring-up + first CV node · **Status:** done

## 1. Camera bring-up

| Item | Result |
|---|---|
| Device | Orbbec **Gemini / Gemini Max** — `2bc5:0614` depth + `2bc5:0511` RGB |
| Model string | `SV1301S_U3`, serial `AY2T74100DW`, firmware `RD3013`, structured-light binocular |
| Driver | `orbbec_camera` (OrbbecSDK_ROS2), launch `gemini.launch.xml` |
| Streams | `/camera/color/image_raw`, `/camera/depth/image_raw`, `*/camera_info` @ ~30 Hz, 640×480 |
| Encodings | colour **`rgb8`** (RGB order), depth **`16UC1`** |

> `astra*.launch.xml` is **not** used — it requests 640×480 depth/IR modes this
> device rejects. `gemini.launch.xml` is correct.

## 2. Calibration decision — factory intrinsics, no checkerboard

Factory calibration is valid; no target needed. Verified at 640×480:

| Stream | K (fx, fy, cx, cy) | D |
|---|---|---|
| Colour | 453.85, 453.85, 327.15, 239.83 | [0.0497, -0.073, 0, 0, 0] |
| Depth  | 453.85, 453.85, 327.15, 239.83 | [0, 0, 0, 0, 0] |

No NaN. Geometric recalibration deferred (only if later found inaccurate).
Colour-specific calibration (grey/white card) folded into FYP 2 threshold work.

## 3. TF verified

- Root frame **`camera_link`**; transforms published on **`/tf` (dynamic, 10 Hz)**, `/tf_static` empty.
- Frames: `camera_link → camera_color_frame → camera_color_optical_frame`, `… → camera_depth_frame → camera_depth_optical_frame`, plus accel/gyro.
- Both optical chains resolve (`tf2_echo`, identity translation, −90°/−90° rotation).

## 4. Work completed

- Confirmed driver install, topics, stream rates, intrinsics, encodings and TF.
- Hardened `ros2_ws/scripts/verify_camera.sh`: checks `/tf` **and** `/tf_static`,
  auto-detects root frame, reports encodings/dimensions, flags empty
  `camera_info.frame_id`, NaN-checks intrinsics, fixes false "no messages".
- Documented calibration status and quirks in `ros2_ws/README.md` §6.
- Updated `PLAN.md` Week 1 checklist, driver name, and Week 5 hand-eye alternatives.
- Ignored Orbbec SDK `Log/` output in `.gitignore`.

## 5. Known driver quirks (upstream, not repo bugs)

- `camera_info` has empty `frame_id` and zero `stamp`; image/point-cloud headers carry the real optical frame.
- Colour and depth report identical `K` (single cached calibration set); colour `D` differs.
- Raw colour is `rgb8` — OpenCV consumers must request `bgr8` (already done in `cucumber_seg_node.py`).

## 6. Next

- Run `cucumber_perception` v1 and confirm live single-instance detections in RViz / `rqt_image_view`.
- Week 2: stability gate → analysis → grade.
