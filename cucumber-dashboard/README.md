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

## Run with the ROS 2 demo

Build the dashboard frontend once from the repository root:

```bash
cd cucumber-dashboard
python3 -m pip install -r server/requirements.txt
npm ci
npm run build
```

Rebuild the ROS workspace after pulling this version because the `GradeResult`
message now includes inspection images. Start `Module_2/ros2_ws/run_demo.sh` as
usual and open `http://<robot-ip>:8000/` on your laptop. The demo starts the
existing FastAPI app and serves the built frontend and API on the same port.
Use `dashboard_http_port:=<port>` if you need a different port.

The machine running ROS needs the existing dashboard database file to display
its records. Put a copy at `cucumber-dashboard/server/data/cucumber.db` on that
machine before starting the demo, or set `CUCUMBER_DB_PATH` to the existing file.
Copy while the old dashboard server is stopped, or use SQLite's backup command
to make a consistent copy. The demo reads and writes that same database.

For local records or upload inference without ROS, use `npm run server`. For
frontend development with hot reload, run `npm run dev` in a separate terminal.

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

1. Serves the dashboard and exposes live ROS state for the browser to poll.
2. Stores ROS grade records and inspection PNGs in SQLite. ROS transfers the PNGs
   with the grade message, so there are no per-grade folders or standalone
   robot database in the demo.
3. Runs manual image uploads through the Module 1 segmentation and grading
   pipeline (`POST /infer`) and stores the result in the same database.

A standalone dashboard backend can optionally mirror a remote robot API with
`ROBOT_API_BASE_URL`. Use this mode when you deliberately want a separate
laptop database.

Endpoints:

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | robot connectivity, arm state, latest grade ID and current frame URL |
| GET | `/records` | newest-first merged history |
| GET | `/records/{id}` | one record |
| GET | `/analytics?days=7` | aggregated grading analytics (`days=0` = all time) |
| DELETE | `/records/{id}` | delete a record and its images |
| POST | `/infer` | multipart image upload + inference |
| GET | `/settings/thresholds` | robot thresholds |
| PUT | `/settings/thresholds` | robot thresholds |
| GET | `/media/live.jpg` | live camera frame |
| GET | `/media/records/{id}/{kind}` | image BLOB from SQLite |

## Database

Default path: `server/data/cucumber.db` (`CUCUMBER_DB_PATH` to override).
The existing SQLite schema is used in both demo and standalone modes:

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
- `defects` — defect segmentation over the ROI, alpha-masked and stored for
  every successful defect analysis, including grade A and zero detections.

The optional remote mirror imports only telemetry records with a valid BGRA `roi`. For an existing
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
