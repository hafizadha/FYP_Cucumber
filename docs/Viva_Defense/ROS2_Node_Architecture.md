# Proposed ROS 2 Node Architecture
## Multi-Criteria Cucumber Grading & Sorting System

---

## System Overview Diagram

```mermaid
flowchart LR

    classDef hw       fill:#455a64,color:#fff,stroke:#263238,font-weight:bold
    classDef driver   fill:#1565c0,color:#fff,stroke:#0d47a1
    classDef percept  fill:#6a1b9a,color:#fff,stroke:#4a148c
    classDef analysis fill:#bf360c,color:#fff,stroke:#7f0000
    classDef fusion   fill:#00695c,color:#fff,stroke:#004d40
    classDef action   fill:#1b5e20,color:#fff,stroke:#003300
    classDef monitor  fill:#37474f,color:#fff,stroke:#263238
    classDef topic    fill:#fffde7,color:#333,stroke:#f9a825,font-size:10px

    %% ═══════════════════════════════════════════
    %% HARDWARE LAYER
    %% ═══════════════════════════════════════════
    subgraph HW[" 🔧  Hardware "]
        direction TB
        CAM(["Astra Pro Camera\nRGB + Depth"]):::hw
        ROBOT(["6-DOF Robot Arm\nRobotedge UM"]):::hw
    end

    %% ═══════════════════════════════════════════
    %% DRIVER LAYER
    %% ═══════════════════════════════════════════
    subgraph DRV[" 📡  ROS 2 Drivers "]
        direction TB
        ASTRA_NODE["astra_camera_node\n─────────────\nOpenNI2 wrapper\nPublishes RGB + Depth + CameraInfo"]:::driver
        ROBOT_NODE["robot_hw_node\n─────────────\nSerial/CAN bridge\nReceives joint trajectory commands"]:::driver
    end

    %% ═══════════════════════════════════════════
    %% MODULE 1 — PERCEPTION
    %% ═══════════════════════════════════════════
    subgraph M1P[" 🔍  Module 1 — Perception "]
        direction TB
        SEG_NODE["cucumber_seg_node\n─────────────\nYOLOv11-seg inference\nOutputs: instance masks,\nROI crops, confidence scores"]:::percept
        DEPTH_NODE["depth_projection_node\n─────────────\nProjects mask centroid into 3D\nusing Astra depth frame\nOutputs: xyz centroid, tilt angle"]:::percept
    end

    %% ═══════════════════════════════════════════
    %% MODULE 1 — ANALYSIS (parallel per instance)
    %% ═══════════════════════════════════════════
    subgraph M1A[" 📐  Module 1 — Analysis  ⟨parallel per cucumber⟩ "]
        direction TB
        CURV_NODE["curvature_analysis_node\n─────────────\nskeletonize → longest path\nRMS deviation / chord length\n→ STRAIGHT / SLIGHTLY_CROOKED / CROOKED"]:::analysis
        COL_NODE["colour_analysis_node\n─────────────\nHSV adaptive two-zone gate\nyellow_pct / green_pct\n→ Grade A / B / C"]:::analysis
        DEF_NODE["defect_detection_node\n─────────────\nYOLOv11-obb inference\nOBB major axis → length mm\nOBB area → cm²\n→ NONE / MINOR / MAJOR / SEVERE"]:::analysis
    end

    %% ═══════════════════════════════════════════
    %% MODULE 1 — GRADE FUSION
    %% ═══════════════════════════════════════════
    subgraph M1G[" ⚖️  Module 1 — Grade Fusion "]
        FUSE_NODE["grade_fusion_node\n─────────────\nApproximateTimeSynchronizer\non instance_id\nVeto rule logic\n→ A / B / C  +  flags"]:::fusion
    end

    %% ═══════════════════════════════════════════
    %% MODULE 2 — ROBOTIC SORTING
    %% ═══════════════════════════════════════════
    subgraph M2[" 🤖  Module 2 — Robotic Sorting "]
        direction TB
        ARM_NODE["arm_controller_node\n─────────────\nConvert grade + xyz to\npick-and-place goal\nTarget bin: A / B / C"]:::action
        MOVEIT["MoveIt 2\n─────────────\nCollision-free path planning\nInverse kinematics\nJoint trajectory execution"]:::action
    end

    %% ═══════════════════════════════════════════
    %% MONITORING
    %% ═══════════════════════════════════════════
    DASH_NODE["dashboard_node\n─────────────\nStreamlit live feed\nGrade history · Metrics\nAnnotated frame overlay"]:::monitor

    %% ═══════════════════════════════════════════
    %% EDGES — Hardware → Drivers
    %% ═══════════════════════════════════════════
    CAM   -->|USB / OpenNI2 SDK| ASTRA_NODE
    ROBOT -->|Serial / CAN| ROBOT_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Sensor Topics
    %% ═══════════════════════════════════════════
    ASTRA_NODE -->|"/astra/color/image_raw\nsensor_msgs/Image"| SEG_NODE
    ASTRA_NODE -->|"/astra/depth/image_raw\nsensor_msgs/Image"| DEPTH_NODE
    ASTRA_NODE -->|"/astra/color/camera_info\nsensor_msgs/CameraInfo"| DEPTH_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Detection → Analysis Fan-out
    %% ═══════════════════════════════════════════
    SEG_NODE -->|"/cucumber/detections\ncucumber_msgs/CucumberDetectionArray\n{instance_id, mask, roi_bgra, confidence}"| CURV_NODE
    SEG_NODE -->|"/cucumber/detections"| COL_NODE
    SEG_NODE -->|"/cucumber/detections"| DEF_NODE
    SEG_NODE -->|"/cucumber/detections"| DEPTH_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Analysis Results → Grade Fusion
    %% ═══════════════════════════════════════════
    CURV_NODE -->|"/cucumber/curvature\ncucumber_msgs/CurvatureResult\n{instance_id, ratio, category}"| FUSE_NODE
    COL_NODE  -->|"/cucumber/colour\ncucumber_msgs/ColourResult\n{instance_id, yellow_pct, green_pct, grade}"| FUSE_NODE
    DEF_NODE  -->|"/cucumber/defects\ncucumber_msgs/DefectResult\n{instance_id, rot_present, scar_mm, scar_cm2, category}"| FUSE_NODE
    DEPTH_NODE -->|"/cucumber/depth3d\ncucumber_msgs/Depth3DResult\n{instance_id, centroid_xyz, tilt_angle_rad}"| FUSE_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Grade Result
    %% ═══════════════════════════════════════════
    FUSE_NODE -->|"/cucumber/grade_result\ncucumber_msgs/GradeResult\n{grade, centroid_xyz, tilt_angle, flags}"| ARM_NODE
    FUSE_NODE -->|"/cucumber/grade_result"| DASH_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Arm Control
    %% ═══════════════════════════════════════════
    ARM_NODE --> MOVEIT
    MOVEIT   -->|"/arm/joint_trajectory\ntrajectory_msgs/JointTrajectory"| ROBOT_NODE

    %% ═══════════════════════════════════════════
    %% EDGES — Monitoring Feeds
    %% ═══════════════════════════════════════════
    SEG_NODE  -->|"/cucumber/vis_frame\nsensor_msgs/Image"| DASH_NODE
    ARM_NODE  -->|"/arm/sort_status\nstd_msgs/String"| DASH_NODE
```

---

## Node Responsibilities

| Node | Package | Maps to (FYP 1 Code) | Key Inputs | Key Outputs |
|---|---|---|---|---|
| `astra_camera_node` | `astra_ros2` | — (hardware driver) | USB / OpenNI2 | `/astra/color/image_raw`, `/astra/depth/image_raw`, `/astra/color/camera_info` |
| `cucumber_seg_node` | `cucumber_perception` | `inference.py` → YOLO predict | `/astra/color/image_raw` | `/cucumber/detections` |
| `depth_projection_node` | `cucumber_perception` | Astra depth frame + mask centroid | `/astra/depth/image_raw`, `/cucumber/detections` | `/cucumber/depth3d` |
| `curvature_analysis_node` | `cucumber_analysis` | `curvature_analysis.py` → `analyze_mask()` | `/cucumber/detections` | `/cucumber/curvature` |
| `colour_analysis_node` | `cucumber_analysis` | `color_analysis.py` → `grade_cucumber()` | `/cucumber/detections` | `/cucumber/colour` |
| `defect_detection_node` | `cucumber_analysis` | *(stub in FYP1; YOLOv11-obb in FYP2)* | `/cucumber/detections` | `/cucumber/defects` |
| `grade_fusion_node` | `cucumber_grading` | `grading.py` → `assign_grade()` | `/cucumber/curvature`, `/cucumber/colour`, `/cucumber/defects`, `/cucumber/depth3d` | `/cucumber/grade_result` |
| `arm_controller_node` | `cucumber_sorting` | *(FYP 2)* | `/cucumber/grade_result` | MoveIt 2 goal |
| `dashboard_node` | `cucumber_dashboard` | `cucumber_dashboard.py` (Streamlit) | `/cucumber/grade_result`, `/cucumber/vis_frame` | Streamlit UI |

---

## Custom Message Types (`cucumber_msgs` package)

```
cucumber_msgs/CucumberDetectionArray
├── std_msgs/Header header
└── CucumberDetection[] detections
      ├── string  instance_id          # frame_id + detection_index
      ├── float32 confidence
      ├── uint8[] mask                 # flattened binary mask (H×W)
      ├── uint8[] roi_bgra             # BGRA ROI crop (alpha = mask)
      ├── uint32  roi_width
      └── uint32  roi_height

cucumber_msgs/CurvatureResult
├── string  instance_id
├── float32 ratio                      # RMS / chord (dimensionless)
└── string  category                   # STRAIGHT | SLIGHTLY_CROOKED | CROOKED

cucumber_msgs/ColourResult
├── string  instance_id
├── float32 yellow_pct
├── float32 green_pct
└── string  grade                      # A | B | C

cucumber_msgs/DefectResult
├── string  instance_id
├── bool    rot_present                # any rot OBB detected
├── float32 max_scar_mm               # longest scar major axis (mm)
├── float32 total_scar_cm2            # total scar OBB area (cm²)
└── string  category                   # NONE | MINOR | MAJOR | SEVERE

cucumber_msgs/Depth3DResult
├── string            instance_id
├── geometry_msgs/Point centroid_xyz  # robot-base frame (m)
└── float32           tilt_angle_rad  # cucumber orientation on tray

cucumber_msgs/GradeResult
├── string            instance_id
├── string            grade            # A | B | C
├── geometry_msgs/Point pick_xyz       # robot-base frame pick target
├── float32           pick_angle_rad
└── string[]          flags            # low_confidence | incomplete_analysis
```

---

## Synchronization Strategy

The `grade_fusion_node` must merge four topics that carry results for the **same cucumber instance**. The standard ROS 2 approach:

```
grade_fusion_node
  └── message_filters.ApproximateTimeSynchronizer(
          [/cucumber/curvature, /cucumber/colour,
           /cucumber/defects,   /cucumber/depth3d],
          queue_size = 10,
          slop       = 0.1   # 100 ms tolerance
      )
      + secondary filter: match on instance_id string
```

Each analysis node stamps the `instance_id` field as `{frame_timestamp}_{detection_index}`. The fusion node discards any merged tuple where `instance_id` values are not identical — ensuring all four results refer to the same physical cucumber.

---

## TF2 Transform Tree

```
world
  └── robot_base_link                  ← robot URDF root
        ├── arm_link_0 → ... → ee_link ← MoveIt 2 controls
        └── camera_mount_link
              └── astra_color_optical  ← camera_info extrinsics
                    └── astra_depth_optical
```

The `depth_projection_node` uses the static transform `astra_color_optical → robot_base_link` (obtained from hand-eye calibration in FYP 2 Priority 3 Phase B) to convert pixel coordinates into robot-base-frame pick coordinates published in `GradeResult.pick_xyz`.

---

## ROS 2 Package Structure

```
ros2_ws/
  src/
    astra_ros2/               ← third-party camera driver
    cucumber_msgs/            ← custom message definitions
    cucumber_perception/
      ├── cucumber_seg_node.py
      └── depth_projection_node.py
    cucumber_analysis/
      ├── curvature_analysis_node.py  ← wraps curvature_analysis.py
      ├── colour_analysis_node.py     ← wraps color_analysis.py
      └── defect_detection_node.py    ← wraps YOLOv11-obb
    cucumber_grading/
      └── grade_fusion_node.py        ← wraps grading.py assign_grade()
    cucumber_sorting/
      ├── arm_controller_node.py
      └── moveit_interface.py
    cucumber_dashboard/
      └── dashboard_node.py           ← wraps Streamlit dashboard
    cucumber_bringup/
      ├── launch/
      │   ├── module1_only.launch.py  ← vision pipeline, no arm
      │   └── full_system.launch.py   ← complete M1 + M2 pipeline
      └── config/
          ├── grading_thresholds.yaml ← STRAIGHT <3%, CROOKED >15%, etc.
          └── model_weights.yaml      ← paths to .pt weight files
```

---

## Data Flow Summary (One Cucumber, End to End)

```
① Astra captures frame
       ↓  /astra/color/image_raw
② YOLOv11-seg detects cucumber → outputs mask + ROI crop
       ↓  /cucumber/detections  (instance_id = "1748001234_0")
③ Three analysis nodes run in PARALLEL on the same detection:
       curvature_analysis_node  →  ratio=0.04 → SLIGHTLY_CROOKED
       colour_analysis_node     →  yellow=2%  → Grade A
       defect_detection_node    →  scar=18mm  → MINOR
   depth_projection_node        →  xyz=(0.32, 0.15, 0.08), angle=12°
       ↓  /cucumber/curvature  /cucumber/colour  /cucumber/defects  /cucumber/depth3d
④ grade_fusion_node synchronises on instance_id, runs veto logic:
       SLIGHTLY_CROOKED + Grade A + MINOR  →  Grade B
       GradeResult { grade=B, pick_xyz=(0.32,0.15,0.08), angle=12°, flags=[] }
       ↓  /cucumber/grade_result
⑤ arm_controller_node sends MoveIt 2 goal → robot picks cucumber → places in bin B
⑥ dashboard_node displays annotated frame + grade breakdown in real time
```

---

## Simulated Panelist Attacks & Strong Defenses

---

### Attack 1 — "Your robot integration is only simulated in Gazebo. What real engineering challenges do you expect when you go physical?"

**Who asks this:** Dr. Narsimlu Kemsaram — simulation-to-reality gap is his primary concern.

> *"Gazebo gives you perfect geometry and no noise. Real hardware fails in ways a simulator never shows. What specific problems are you anticipating?"*

**Defense:**

Three specific challenges are anticipated and explicitly scoped to FYP 2:

**1. Hand-eye calibration.**
The `depth_projection_node` converts pixel coordinates to robot-base-frame pick positions using a static TF2 transform from `astra_color_optical → robot_base_link`. In simulation this transform is defined exactly in the URDF. On the physical robot it must be measured empirically — standard checkerboard calibration procedure across multiple arm poses. Without this, the arm picks at systematically offset positions even when the vision is correct.

**2. Gripper-cucumber contact.**
MoveIt treats the gripper as a rigid body. Real cucumbers vary in diameter (2–4 cm), surface texture (waxy), and stiffness (soft rot cases). The gripper open/close gap must be tuned against real cucumbers — simulation cannot predict this.

**3. IR depth noise on curved, waxy surfaces.**
The Astra uses structured IR light. Curved, shiny cucumber surfaces produce specular IR reflection causing depth dropouts near the cucumber's curved edges. The `depth_projection_node` must use median pooling over a small centroid region — not a single pixel depth value — to get a stable pick height. This noise pattern does not appear in Gazebo's idealised depth simulation.

Simulation validates the logic: trajectory sequences, bin positions, collision objects, and grade-to-bin routing are all verified before hardware is touched. Physical deployment builds on a verified logical foundation.

---

### Attack 2 — "Why ROS 2? For a two-node pipeline, this is massive overhead. A serial script with a direct command would work."

**Who asks this:** Dr. Narsimlu — he has built autonomous systems and knows when middleware is overkill.

> *"ROS 2 adds 0.5–2 s overhead. You have a vision node and an arm node. Why not a direct function call?"*

**Defense:**

**1. MoveIt 2 is not separable from ROS 2.** MoveIt 2 communicates exclusively via ROS 2 action servers and `trajectory_msgs/JointTrajectory`. There is no standalone API. Choosing MoveIt means choosing ROS 2.

**2. The three analysis nodes run in parallel, not in series.** Curvature, colour, and defect nodes all subscribe to `/cucumber/detections` and process simultaneously. A serial script would execute them sequentially. The `ApproximateTimeSynchronizer` in `grade_fusion_node` collects all three results concurrently before grading — reducing analysis time from sum-of-times to max-of-times.

**3. ROS Bag logging enables offline replay debugging.** Every topic is automatically recorded. I can replay a wrong-grade incident offline without the physical robot present — critical when lab hardware time is limited.

The 0.5–2 s overhead is budgeted into the 15 s NFR. If it is the binding constraint after physical integration, the vision-to-arm handoff can be tightened to a direct ROS 2 service call while keeping ROS 2 for MoveIt — a targeted change, not a rewrite.

---

### Attack 3 — "What happens if the model fails to detect a cucumber? Does the arm try to pick empty space?"

**Who asks this:** Dr. Narsimlu — he thinks about failure modes first.

**Defense:**

The system is safe-by-default: **no detection → no message published → arm stays at rest pose**.

Three protection layers:

**Layer 1 — Confidence threshold.** Detections below 0.5 confidence are discarded before `/cucumber/detections` is published. The model trained at mAP@50 = 0.953, so 0.5 conservatively filters the weak-detection tail.

**Layer 2 — ROI sanity check.** The perception node validates that each detected ROI has a plausible cucumber aspect ratio (1.5–5:1) and area before passing it downstream. A shadow or tray edge would fail this.

**Layer 3 — Action requires message.** `arm_controller_node` only executes on receipt of a `/cucumber/grade_result`. Nothing published = no action. Inaction is the failure mode, not erroneous movement.

The `GradeResult.flags` field carries a `low_confidence` flag for detections between 0.5–0.8, allowing the dashboard to display a warning without blocking the sort.

---

### Attack 4 — "15 seconds per cucumber is commercially unviable. Industrial sorters process 3–5 per second."

**Who asks this:** Dr. Narsimlu — industrial throughput is the most direct deployment challenge.

**Defense:**

Agreed — 15 s is not commercial throughput. This is an explicitly scoped proof-of-concept. The grading accuracy question and the throughput question are decoupled: this FYP answers accuracy; throughput is a hardware replacement.

The 15 s budget is: ~1 s vision pipeline + 0.5–2 s ROS 2 overhead + 1–3 s MoveIt planning + 5–10 s robot execution at safe student-prototype speeds. The arm motion time is a hardware constraint — stepper motors at conservative angular velocities — not a software problem.

Path to commercial throughput is known and does not require changing the vision pipeline:
1. GPU inference → ~50 ms vision (vs ~1 s CPU)
2. Industrial arm (UR5/FANUC) → 0.5–1 s motion (vs 5–10 s)
3. Pipelined operation → camera grades cucumber N+1 while arm sorts N
4. Conveyor + deflector gates → eliminates the arm pick step entirely

---

### Attack 5 — "Your system grades one cucumber at a time. A real tray has 5–10 cucumbers. How does it scale?"

**Who asks this:** Dr. Narsimlu — real operating conditions.

**Defense:**

The vision pipeline already handles multiple cucumbers in a single inference pass. YOLOv11 outputs a `CucumberDetectionArray` — all instances detected in one frame. All three analysis nodes process every instance in that array in parallel. `grade_fusion_node` emits a `GradeResult` per `instance_id`.

The bottleneck is the arm, not the vision. Five cucumbers on a tray are all graded in approximately one vision cycle (~1 s). The arm controller queues the grade results and sorts them sequentially — the vision pipeline is never blocked during arm execution. For a proof-of-concept, 5 × 15 s = 75 s is acceptable. The conveyor architecture (FYP 2+) eliminates sequential arm sorting entirely.
