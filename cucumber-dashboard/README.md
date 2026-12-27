# AgroBot · Cucumber Grading Dashboard

Frontend + local backend for the multi-criteria cucumber grading & sorting
system (FYP 2). Four tabs: **Live** (camera feed + current grade), **Records**
(grading history with images), **Analytics** (aggregated grading insights), and
**Settings** (grading thresholds).

> Connecting the robot (`Module_2/ros2_ws` + `cucumber_telemetry`) to this laptop
> over Ethernet? See [docs/MODULE2_ETHERNET_SETUP.md](docs/MODULE2_ETHERNET_SETUP.md).

## Requirements

- Node.js 22.12+
- Python 3.10+
- The grading models/scripts from `FYP_Cucumber` for manual upload inference
  (expected at `..` by default)

## Run

From the repository root, enter `cucumber-dashboard/` in each terminal.

Terminal 1 — backend (laptop store + inference + robot relay):

```bash
pip install -r server/requirements.txt
ROBOT_API_BASE_URL=http://<robot-ip>:8000 \
npm run server
```

Terminal 2 — frontend:

```bash
npm install
npm run dev
```

Open the printed URL (default http://localhost:5173). The frontend defaults to
the local backend at `http://localhost:8000`.

Without a robot, the backend still runs for local records and manual upload
inference:

```bash
npm run server
```

Forground-only mock UI (no backend):

```bash
VITE_USE_MOCK=true npm run dev
```

## Other scripts

```bash
npm run build    # typecheck + production build to dist/
npm run lint     # oxlint
npm run preview  # serve the production build
```

The backend also serves `dist/` at `/` when it exists, so `npm run build` then
`npm run server` gives a single-process deployment at http://localhost:8000.

## Backend

`server/` is a FastAPI + SQLite service that:

1. Mirrors the robot `cucumber_telemetry/dashboard_bridge` records and their images into the laptop database over HTTP. The robot must run the updated `ROS2_WS` analysis node that saves
   ROI/mask-based outputs.
2. Serves the same contract to the dashboard, so the browser only talks to the
   laptop backend.
3. Runs manual image uploads through the `FYP_Cucumber` Module 1 segmentation
   and grading pipeline (`POST /infer`) and stores the result in the same
   database.

Endpoints:

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | robot connectivity, arm state, latest grade ID and current frame URL |
| GET | `/records` | newest-first merged history |
| GET | `/records/{id}` | one record |
| GET | `/analytics?days=7` | aggregated grading analytics (`days=0` = all time) |
| DELETE | `/records/{id}` | delete a record and its images |
| POST | `/infer` | multipart image upload + inference |
| GET | `/settings/thresholds` | proxied robot thresholds |
| PUT | `/settings/thresholds` | proxied robot thresholds |
| GET | `/media/live.jpg` | proxied live camera frame |
| GET | `/media/records/{id}/{kind}` | image BLOB from SQLite |

## Database

Default path: `server/data/cucumber.db` (`CUCUMBER_DB_PATH` to override).
The schema is intentionally identical to the robot side
(`cucumber_telemetry/storage.py`):

- `records` — one row per graded cucumber (`id`, `timestamp`, `grade`,
  `confidence`, `flags`, curvature/colour/defect fields, optional pick pose,
  `arm_status`, `created_at`).
- `record_images` — `(record_id, kind, mime_type, data)` with `kind` in
  `roi`, `colorOverlay`, `curvatureOverlay`, `defects`.
- `counters` — monotonic robot record ids.

Deleted record ids are kept in `deleted_records` as tombstones so a record
deleted locally is not re-imported by the robot sync.

Telemetry records (`cuke_0001`, ...) and manual uploads (`upload_...`) share
the same tables and the same record/image schema.

### The four record images

All four are derived from the segmentation ROI produced by
`cucumber_seg_node`, never from the detection bounding box:

- `roi` — BGRA crop; alpha is the cleaned segmentation mask.
- `curvatureOverlay` — final curvature summary plot only, over the masked ROI.
- `colorOverlay` — colour-zone segmentation over the ROI, alpha-masked.
- `defects` — defect segmentation over the ROI, alpha-masked; only stored when
  a defect is detected.

Telemetry records without a valid BGRA `roi` are not imported. For an existing
database, regenerate/clean the images with:

```bash
python3 -m server.migrate
```

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `DASHBOARD_HOST` | `127.0.0.1` | bind address |
| `DASHBOARD_PORT` | `8000` | backend port |
| `DASHBOARD_PUBLIC_BASE_URL` | `http://localhost:<port>` | media URL base |
| `DASHBOARD_HISTORY_MAX` | `500` | max records returned |
| `ROBOT_API_BASE_URL` | empty | e.g. `http://192.168.68.50:8000` |
| `ROBOT_SYNC_INTERVAL_S` | `5` | REST catch-up poll |
| `ROBOT_REQUEST_TIMEOUT_S` | `8` | robot HTTP timeout |
| `CUCUMBER_DB_PATH` | `server/data/cucumber.db` | SQLite file |
| `FYP_ROOT` | `..` | Module 1/model location |
| `MAX_UPLOAD_MB` | `25` | upload size limit |
