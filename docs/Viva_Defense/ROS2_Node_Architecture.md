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
