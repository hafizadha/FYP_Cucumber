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

Start the standalone dashboard backend from `cucumber-dashboard`:

```bash
npm run server
```

In a second terminal, rebuild/source the ROS workspace after pulling the update
and run `./run_demo.sh` from `Module_2/ros2_ws`. The ROS bridge sends records,
inspection images, arm status, and camera previews to the backend at
`http://127.0.0.1:8000` by default. Open `http://localhost:8000/` in the browser.
Only the standalone backend serves HTTP and opens SQLite.

To run the backend on a separate laptop, set `DASHBOARD_HOST=0.0.0.0` before
starting it, set `DASHBOARD_API_URL=http://<laptop-ip>:8000` before launching ROS
on the robot. Threshold changes apply to the Module 1
configuration in the backend's checkout.

`npm run dev` is available for frontend development with hot reload.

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

Endpoints:

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | robot connectivity, arm state, latest grade ID and current frame URL |
| GET | `/records` | newest-first grading history |
| GET | `/records/{id}` | one record |
| GET | `/analytics?days=7` | aggregated grading analytics (`days=0` = all time) |
| DELETE | `/records/{id}` | delete a record and its images |
| POST | `/telemetry/live` | ROS arm state and JPEG preview |
| POST | `/telemetry/records` | ROS grade and inspection PNGs |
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
Deleted record IDs stay in `deleted_records` so a retried delivery cannot
restore a deleted record. Telemetry records and manual uploads share the same
record and image tables.

### The four record images

All four are derived from the segmentation ROI produced by
`cucumber_seg_node`, never from the detection bounding box:

- `roi` — BGRA crop; alpha is the cleaned segmentation mask.
- `curvatureOverlay` — final curvature summary plot only, over the masked ROI.
- `colorOverlay` — colour-zone segmentation over the ROI, alpha-masked.
- `defects` — defect segmentation over the ROI, alpha-masked; only stored when
  a defect is detected.

For an existing database, regenerate or clean up the inspection images with

```bash
python3 -m server.migrate
```

## Configuration

| Variable | Default | Notes |
|---|---|---|
| `DASHBOARD_HOST` | `127.0.0.1` | bind address |
| `DASHBOARD_PORT` | `8000` | backend port |
| `DASHBOARD_PUBLIC_BASE_URL` | request origin | media URL base |
| `DASHBOARD_HISTORY_MAX` | `500` | max records returned |
| `DASHBOARD_API_URL` | `http://127.0.0.1:8000` | server address used by the ROS bridge |
| `CUCUMBER_DB_PATH` | `server/data/cucumber.db` | SQLite file |
| `FYP_ROOT` | `..` | Module 1/model location |
| `MAX_UPLOAD_MB` | `25` | upload size limit |
