# Module 2 — Ethernet Setup: Robot ↔ Laptop Dashboard

How to run the **robot** (`FYP_Cucumber/Module_2/ros2_ws` + `cucumber_telemetry`)
and the **laptop dashboard** (`cucumber-dashboard`) on the same Ethernet link so
that grading records and the live camera feed appear on the laptop.

---

## 0. TL;DR

1. Give the robot and laptop static IPs on the same subnet (e.g.
   `192.168.50.10` / `192.168.50.20`).
2. On the **robot**, launch the stack **with the telemetry bridge enabled** and
   an explicit public host:
   ```bash
   ./run_module1.sh hardware:=true with_sort:=true \
     with_dashboard:=true dashboard_public_host:=192.168.50.10
   ```
3. On the **laptop**, either
   - **Direct mode:** `npm run dev`, then in **Settings** set
     API `http://192.168.50.10:8000` and WS `ws://192.168.50.10:8765/live`; or
   - **Relay mode (recommended for history + upload inference):**
     ```bash
     ROBOT_API_BASE_URL=http://192.168.50.10:8000 \
     ROBOT_WS_URL=ws://192.168.50.10:8765/live \
     npm run server
     ```
     and leave the dashboard on `http://localhost:8000`.
4. Verify `curl http://192.168.50.10:8000/health` on the laptop.

Two gotchas that cause most failures:

- The robot WebSocket is on **port 8765**, *not* 8000.
- `dashboard_public_host` must be set to the robot's Ethernet IP; the
  auto-detect relies on an internet route and returns `localhost` on an
  isolated link, which breaks record images.

---

## 1. Architecture

```
 ROBOT (ROS 2 Humble)                                   LAPTOP
┌──────────────────────────────────────────────┐   ┌─────────────────────────┐
│ Orbbec camera ──▶ cucumber_perception        │   │ Browser                 │
│                   (seg + analysis)           │   │  http://localhost:5173  │
│                        │                     │   │        │                │
│        /cucumber/{detections,grade_result,   │   │        │ REST + WS      │
│        curvature_result,colour_result,       │   │        ▼                │
│        defect_result}                        │   │ dashboard backend :8000 │
│                        │                     │   │  (optional relay)       │
│                        ▼                     │   └───────────┬─────────────┘
│              cucumber_telemetry              │               │
│              dashboard_bridge                │◀──────────────┘
│              REST :8000 / WS :8765           │   Ethernet (static IPs)
│              + SQLite records                │
└──────────────────────────────────────────────┘
```

- **Direct mode:** browser talks straight to the robot bridge
  (`http://<robot>:8000`, `ws://<robot>:8765/live`). Lowest latency; no laptop
  backend needed. No local history DB and no manual-upload inference.
- **Relay mode:** laptop FastAPI backend mirrors the robot into a local SQLite
  DB (`server/data/cucumber.db`), proxies the live frame, and adds manual image
  upload inference. Browser only talks to `localhost:8000`.
- **Live feed:** a JPEG frame pushed as `{type:"frame"}` WebSocket events at
  `frame_throttle_hz` (default 5 Hz), not a video stream.
- **Data:** one record per graded cucumber, pushed on `{type:"grade"}`, plus
  `arm` status events (`IDLE` / `GRADING` / `SORTING`).

---

## 2. IP plan

Use a dedicated point-to-point Ethernet link (cable directly between the two
machines or through an unmanaged switch). No gateway/DNS is required.

| Device | Interface | Address | Services |
|---|---|---|---|
| Robot | `eth0` (or `enp*`) | `192.168.50.10/24` | TCP 8000 (REST), 8765 (WS) |
| Laptop | `eth0` (or `enp*`) | `192.168.50.20/24` | Vite 5173 / backend 8000 (local only) |

Find the interface name on each machine:

```bash
ip -br addr
ip route
```

### 2.1 Configure a static IP (NetworkManager, persistent)

Robot:

```bash
sudo nmcli con add type ethernet ifname eth0 con-name cucumber-eth \
  ipv4.method manual ipv4.addresses 192.168.50.10/24 \
  ipv4.never-default yes ipv6.method ignore
sudo nmcli con up cucumber-eth
```

Laptop:

```bash
sudo nmcli con add type ethernet ifname eth0 con-name cucumber-eth \
  ipv4.method manual ipv4.addresses 192.168.50.20/24 \
  ipv4.never-default yes ipv6.method ignore
sudo nmcli con up cucumber-eth
```

Replace `eth0` with the real interface. `ipv4.never-default yes` keeps the
laptop's Wi-Fi as the default route so internet still works. The profile name
(`cucumber-eth`) is arbitrary; an existing profile such as
`Wired connection 1` is fine as long as it uses `ipv4.method manual` and the
address above.

### 2.2 Verify the link

```bash
# on the laptop
ping -c 3 192.168.50.10
ip -br addr show eth0

# on the robot
ping -c 3 192.168.50.20
```

If ping fails: check the cable/link LEDs, confirm both are on the same `/24`,
and make sure both interfaces are `UP`.

### 2.3 Open the robot firewall

On the robot, allow the dashboard ports from the laptop subnet:

```bash
sudo ufw allow from 192.168.50.0/24 to any port 8000 proto tcp
sudo ufw allow from 192.168.50.0/24 to any port 8765 proto tcp
sudo ufw status
```

If `ufw` is inactive, no action is needed.

---

## 3. Robot setup

### 3.1 Prerequisites (one-time)

- ROS 2 Humble sourced: `source /opt/ros/humble/setup.bash`
- Orbbec driver workspace built (provides `orbbec_camera`)
- `cocoabot_ws` built (provides `cocoabot_moveit_config`,
  `ros_robot_controller`)
- System Python deps: `rclpy`, `cv_bridge`, `opencv-python`, `numpy`, `torch`,
  `ultralytics`, plus `scikit-image`, `skan`, `supervision`
- Dashboard bridge deps: `fastapi` + `uvicorn`. On Ubuntu 22.04 install them
  with `sudo apt install python3-fastapi python3-uvicorn` (or
  `python3 -m pip install --user fastapi uvicorn`). Without them
  `dashboard_bridge` exits immediately with `ModuleNotFoundError`.
- Module 1 weights: `models/cuke_seg.pt`
- The full `FYP_Cucumber` tree on the robot (`Module_1` **and** `Module_2`).
  The telemetry bridge discovers the repo root from `Module_1/scripts/config.py`
  to read thresholds and the analysis PNGs.

Check the analytics deps:

```bash
python3 -c "import cv2, torch, ultralytics, cv_bridge, skan, supervision; print('deps ok')"
python3 -c "import fastapi, uvicorn; print('dashboard deps ok')"
```

### 3.2 Build the workspace

`cucumber_telemetry` must be built (it provides the `dashboard_bridge`
executable). A normal `colcon build` builds all packages:

```bash
cd <path-to>/FYP_Cucumber/Module_2/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
source install/setup.bash

# sanity check
ros2 pkg prefix cucumber_telemetry
ros2 pkg executables cucumber_telemetry     # -> dashboard_bridge
```

### 3.3 Launch with telemetry enabled

`dashboard_bridge` is **off by default** (`with_dashboard:=false`). Enable it
explicitly and pin the public host to the robot's Ethernet IP:

```bash
cd <path-to>/FYP_Cucumber/Module_2/ros2_ws
ORBBEC_WS=/home/robotic/workspaces/ros2_ws \
COCOABOT_WS=/home/robotic/workspaces/cocoabot_ws \
./run_module1.sh hardware:=true with_sort:=true \
  with_dashboard:=true \
  dashboard_public_host:=192.168.50.10
```

Flags:

| Flag | Why |
|---|---|
| `hardware:=true` | Drives the real bus servos (omit for bench testing). |
| `with_sort:=true` | Actually moves the arm after a grade. Without it, grading only. |
| `with_dashboard:=true` | Starts `dashboard_bridge` (REST :8000 + WS :8765). Also enables `publish_vis`. |
| `dashboard_public_host:=<robot-ip>` | **Required** on an isolated link; used in record/live image URLs. |

The demo wrappers behave the same way: `run_autonomous.sh` and `run_demo.sh`
enable `dashboard_bridge` by default and pin `dashboard_public_host` to
`192.168.50.10`, so no extra flags are needed on the Ethernet link. All three
wrappers accept the same launch overrides and honour an explicit
`with_dashboard:=false` or `dashboard_public_host:=...`. The default host can
also be changed per run:

```bash
DASHBOARD_PUBLIC_HOST=192.168.50.11 ./run_autonomous.sh
```

Useful launch overrides:

```bash
# vision only, no arm, no sorting — good for first Ethernet test
./run_module1.sh with_arm:=false with_sort:=false hardware:=false \
  with_dashboard:=true dashboard_public_host:=192.168.50.10

# different ports if 8000/8765 are taken
./run_module1.sh with_dashboard:=true \
  dashboard_http_port:=8080 dashboard_ws_port:=8766 \
  dashboard_public_host:=192.168.50.10
```

The bridge reads its defaults from
`src/cucumber_telemetry/config/telemetry.yaml` (`bind_host: 0.0.0.0`,
`http_port: 8000`, `ws_port: 8765`, `public_host: ""`).

### 3.4 Run the bridge alone (no camera) — optional test

If you only want to confirm the network contract, start the bridge directly:

```bash
source /opt/ros/humble/setup.bash
source <path-to>/FYP_Cucumber/Module_2/ros2_ws/install/setup.bash
ros2 run cucumber_telemetry dashboard_bridge --ros-args \
  -p bind_host:=0.0.0.0 \
  -p public_host:=192.168.50.10
```

It will answer `/health` and `/records` (empty until a grade arrives), but the
live feed stays empty without the camera node.

### 3.5 Verify on the robot

```bash
# services listening on all interfaces
ss -ltnp | grep -E ':(8000|8765)'

# REST health
curl -s http://192.168.50.10:8000/health

# raw camera frames are flowing
ros2 topic hz /camera/color/image_raw

# grading topics
ros2 topic list | grep cucumber
ros2 topic echo /cucumber/grade_result --once

# live frame (should be a non-empty JPEG)
curl -s -o /tmp/live.jpg http://192.168.50.10:8000/media/live.jpg
file /tmp/live.jpg
```

Expected `/health` shape:

```json
{"ok": true, "records": 0, "clients": 0, "armStatus": "IDLE"}
```

---

## 4. Laptop setup

The dashboard source is already at `~/FYP/cucumber-dashboard`.

```bash
cd ~/FYP/cucumber-dashboard
npm install
```

### Option A — Direct mode (simplest)

The browser talks directly to the robot bridge.

```bash
npm run dev
```

Open `http://localhost:5173`, go to **Settings → Backend Connection**, and set:

| Field | Value |
|---|---|
| API base URL | `http://192.168.50.10:8000` |
| WebSocket URL | `ws://192.168.50.10:8765/live` |
| Live refresh (ms) | `500`–`1000` |

**Reload the page** after saving — the live subscription is created when the
Live tab mounts, so an already-open socket keeps the old endpoint until reload.

Notes:

- The default WS URL in `src/lib/defaults.ts` is `ws://localhost:8000/live`
  (port **8000**). You must change it to the robot's **8765** port.
- Settings are persisted in browser `localStorage`.
- No laptop backend is involved: **Records/History comes from the robot** and
  the **manual upload inference button will not work** (the robot bridge has no
  `/infer` endpoint).

### Option B — Relay mode (recommended for full dashboard)

The laptop backend mirrors the robot into local SQLite, re-serves media, and
adds upload inference.

**Terminal 1 — backend:**

```bash
cd ~/FYP/cucumber-dashboard
python3 -m venv .venv
source .venv/bin/activate
pip install -r server/requirements.txt

ROBOT_API_BASE_URL=http://192.168.50.10:8000 \
ROBOT_WS_URL=ws://192.168.50.10:8765/live \
npm run server
```

`ROBOT_WS_URL` **must be set explicitly**. If omitted, the backend derives it
from `ROBOT_API_BASE_URL` as `ws://<robot>:8000/live`, but the robot bridge
serves WebSocket on **8765**, so you would get no live feed.

**Terminal 2 — frontend:**

```bash
cd ~/FYP/cucumber-dashboard
npm run dev
```

Open `http://localhost:5173` and leave **Settings** at the defaults:

| Field | Value |
|---|---|
| API base URL | `http://localhost:8000` |
| WebSocket URL | `ws://localhost:8000/live` |
| Live refresh (ms) | `1000` |

**Single-process alternative** (backend serves the built UI on :8000):

```bash
npm run build
ROBOT_API_BASE_URL=http://192.168.50.10:8000 \
ROBOT_WS_URL=ws://192.168.50.10:8765/live \
npm run server
# open http://localhost:8000
```

Relay backend environment variables:

| Variable | Default | Use here |
|---|---|---|
| `ROBOT_API_BASE_URL` | empty | `http://192.168.50.10:8000` |
| `ROBOT_WS_URL` | derived (wrong port) | `ws://192.168.50.10:8765/live` |
| `DASHBOARD_HOST` | `127.0.0.1` | `0.0.0.0` only if other devices must reach the laptop backend |
| `DASHBOARD_PORT` | `8000` | change if busy |
| `ROBOT_SYNC_INTERVAL_S` | `5` | REST catch-up poll interval |
| `CUCUMBER_DB_PATH` | `server/data/cucumber.db` | local history DB |

---

## 5. End-to-end verification checklist

On the **laptop**:

```bash
# 1. Link
ping -c 3 192.168.50.10

# 2. Robot REST reachable
curl -s http://192.168.50.10:8000/health

# 3. Live JPEG reachable
curl -s -o /tmp/robot-live.jpg http://192.168.50.10:8000/media/live.jpg
file /tmp/robot-live.jpg

# 4. Records reachable
curl -s http://192.168.50.10:8000/records | head -c 300

# 5. Relay mode only: local backend mirrors the robot
curl -s http://localhost:8000/health
curl -s http://localhost:8000/records | head -c 300
```

In the dashboard:

1. Header shows **Connected · idle** (or `grading`/`sorting`).
2. **Live** tab shows the camera image and `LIVE`.
3. Place a cucumber in view, hold still (~5 frames at default settings).
4. A grade event updates the analytics panel and arm status.
5. **Records** tab shows the new record with ROI/colour/curvature/defect images.
6. **Settings → Save changes** writes thresholds to the robot's
   `Module_1/config.yaml` (requires the robot/backend to be reachable).

---

## 6. Data and media flow

| Event / endpoint | Source | Consumer |
|---|---|---|
| `WS /live` → `connect` | bridge / backend | dashboard marks LIVE |
| `WS /live` → `frame` | bridge (throttled JPEG URL) | `<img src=.../media/live.jpg?v=N>` |
| `WS /live` → `grade` | `GradeResult` after analysis | Live analytics + Records |
| `WS /live` → `arm` | `/cucumber/scan_enable` + grade timing | header/arm status |
| `GET /records` | robot SQLite (direct) or laptop SQLite (relay) | Records tab |
| `GET /media/records/{id}/{kind}` | SQLite BLOB (`roi`, `colorOverlay`, `curvatureOverlay`, `defects`) | record detail |
| `GET/PUT /settings/thresholds` | robot `Module_1/config.yaml` | Settings tab |
| `POST /infer` | laptop backend only | manual upload inference |

Record images are read from the analysis output
(`Module_2/output/grading/<instance_id>/*.png`) when a grade arrives and stored
as BLOBs in `Module_2/output/cucumber.db` on the robot. In relay mode the laptop
re-fetches and stores them in its own DB.

---

## 7. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `curl :8000/health` hangs | Wrong IP/subnet, interface down, or robot firewall. Re-check §2 and `ss -ltnp` on the robot. |
| Dashboard stays **OFFLINE** | WS URL wrong. Use `ws://<robot>:8765/live` (port 8765), not 8000. Reload the page after changing Settings. |
| Live pane empty, `/media/live.jpg` returns 503 | Camera not publishing or topic mismatch. Check `ros2 topic hz /camera/color/image_raw` and `live_frame_topic` in `telemetry.yaml`. |
| Live feed works, record images are broken | `dashboard_public_host` is wrong/empty. On an isolated link auto-detect returns `localhost`. Relaunch with `dashboard_public_host:=192.168.50.10`. |
| Records never appear | The bridge only stores records with a valid masked BGRA ROI. Ensure `cucumber_analysis_node` runs and writes `Module_2/output/grading/<id>/roi.png`; check `publish_vis` (auto-on with `with_dashboard`). |
| Upload inference fails in direct mode | Expected: the robot bridge has no `/infer`. Use relay mode. |
| **Save changes** in Settings fails | Robot unreachable, or `Module_1/config.yaml` not writable. Check `/health` and the bridge logs. |
| Relay mode has records but no live feed | `ROBOT_WS_URL` omitted → backend tried `ws://<robot>:8000/live`. Set it to port 8765. |
| Port already in use | Robot: `dashboard_http_port:=8080 dashboard_ws_port:=8766`, then update Settings/proxy env. Laptop: `DASHBOARD_PORT=8001`. |
| Works on robot, not over Ethernet | Robot `public_host` set to `127.0.0.1`/hostname. Use the Ethernet IP. |
| Intermittent disconnects | Bad cable/USB-Ethernet adapter, duplicate IP, or Wi-Fi also on `192.168.50.x`. Keep the robot link on a unique subnet. |
| Timestamps look off | The robot stamps records. Optional: enable NTP on both, or accept the robot clock. |

---

## 8. Notes and limits

- The bridge has **no authentication** and CORS is `*`. Use a direct cable or a
  trusted/isolated network only.
- Live video is a polled JPEG (`frame_throttle_hz`, default 5 Hz), not RTSP.
  Raise `frame_throttle_hz` in `telemetry.yaml` if you need smoother previews.
- `with_dashboard:=false` is the shipped default. If you always want telemetry,
  change the default in
  `src/cucumber_bringup/launch/module1_only.launch.py`:
  `DeclareLaunchArgument("with_dashboard", default_value="true", ...)`.
- Grading continues even if the laptop is absent; the bridge just buffers
  records in the robot SQLite DB.
- To expose the laptop dashboard to other devices on the LAN, run the backend
  with `DASHBOARD_HOST=0.0.0.0` and set `DASHBOARD_PUBLIC_BASE_URL` to the
  laptop's LAN URL so media links resolve.

---

## 9. Command summary

**Robot**

```bash
# build once
cd <repo>/Module_2/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install && source install/setup.bash

# run with telemetry
ORBBEC_WS=/home/robotic/workspaces/ros2_ws \
COCOABOT_WS=/home/robotic/workspaces/cocoabot_ws \
./run_module1.sh hardware:=true with_sort:=true \
  with_dashboard:=true dashboard_public_host:=192.168.50.10

# demo wrappers: telemetry + Ethernet public host are on by default
./run_autonomous.sh hardware:=true
./run_demo.sh hardware:=true

# disable telemetry or use a different robot IP
./run_autonomous.sh with_dashboard:=false
DASHBOARD_PUBLIC_HOST=192.168.50.11 ./run_demo.sh
```

**Laptop — direct**

```bash
cd ~/FYP/cucumber-dashboard
npm install && npm run dev
# Settings: http://192.168.50.10:8000 + ws://192.168.50.10:8765/live
```

**Laptop — relay**

```bash
cd ~/FYP/cucumber-dashboard
python3 -m venv .venv && source .venv/bin/activate
pip install -r server/requirements.txt

ROBOT_API_BASE_URL=http://192.168.50.10:8000 \
ROBOT_WS_URL=ws://192.168.50.10:8765/live \
npm run server

# second terminal
npm run dev
```
