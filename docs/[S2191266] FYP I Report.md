Faculty of Computer Science and Information Technology University of Malaya Department of Artificial Intelligence 

## **WIA3002 ACADEMIC PROJECT I FINAL YEAR PROJECT REPORT** 

Cucumber Grading & Sorting System with YOLO-Based Detection and Segmentation 

## **Prepared by** 

Hafiz Adha bin Mohd Azahari S2191266 

## **Supervised by** 

Dr. Zati Hakim Azizul Hasan 

## **ABSTRACT** 

In some agricultural industries, manual cucumber grading by workers causes several gaps as the process relies on subjective judgment which causes grading standards to differ from worker to worker. This makes it difficult to maintain consistent output quality across batches. Manual workflows also capture no real-time data  so farm managers have no digital logs or traceability for produce quality. 

This project introduces a cucumber grading and sorting system that use a YOLO-based computer vision pipeline to evaluate cucumbers based on three quality criteria which are curvature, surface coloring and surface defects. The pipeline uses a YOLOv11 segmentation model to isolate cucumbers and crop the region of interest (ROI). The cropped image is then analysed for curvature using a chord-based formula, for coloring using OpenCV color space analysis and for surface defects using a YOLOv11 detection model. The results from all three criteria are combined using rule-based grading to assign a final grade of A, B or C. The assigned grade along with all quantitative measurements is logged to an analytics dashboard. The system also integrates with a 6-DOF robotic arm via ROS 2 and MoveIt for automated pick-and-place sorting. 

The current progress includes completing and validating the YOLOv11 cucumber segmentation model, which achieved a mAP@50 of 0.953, significantly exceeding its non-functional requirement. The curvature module is fully implemented along with the robotic arm motion planning. All incomplete modules and sub-modules are scheduled to be executed during FYP2 

1 

## **ACKNOWLEDGEMENT** 

I want to thank my supervisor **Dr. Zati Hakim Azizul Hasan** for her guidance and feedback throughout this project. She helped me work through the harder technical decisions especially in how I structured the grading pipeline and defended these choices. 

Special thanks also to **Dr. Fathiah Mohamed Zuki** , the Head of CoEFSIF at the Department of Chemical Engineering of University of Malaya for agreeing to collaborate on this project. Her expertise in intelligent farming grounded the system's grading criteria and requirements for this project. 

And to my family and friends, thank you for the patience and encouragement you gave me throughout the whole project. It carried more weight than I probably showed. 

2 

## **TABLE OF CONTENTS** 

|**ABSTRACT**|**1**|
|---|---|
|**ACKNOWLEDGEMENT**|**2**|
|**TABLE OF CONTENTS**|**3**|
|**LIST OF FIGURES**|**4**|
|**LIST OF TABLES**|**5**|
|**GLOSSARY**|**6**|
|**CHAPTER 1: INTRODUCTION**|**7**|
|1.1 Background|7|
|1.2 Motivation|7|
|1.2.1 AI Vision and Computer Vision|7|
|1.2.2 YOLO Model|7|
|1.2.3 Pick and Place Robot|8|
|1.3 Problem Statement|8|
|1.4 Scope & Assumptions|9|
|1.5 Objectives|9|
|**CHAPTER 2: LITERATURE REVIEW**|**10**|
|**CHAPTER 3: METHODOLOGY, REQUIREMENTS & ANALYSIS AND DESIGN**|**12**|
|3.1 Research Methodology|12|
|3.2 Requirements|13|
|3.2.1 Functional Requirements|13|
|3.2.2 Non-functional Requirements|13|
|3.3 Analysis & Design|14|
|3.3.1 Module 1: Computer Vision System|15|
|3.3.2 Module 2: Pick & Place Robot Integration|17|
|3.3.3 Module 3: System Testing & Evaluation|18|
|**CHAPTER 4: TECHNICAL IMPLEMENTATION**|**19**|
|4.1 Hardware & Tools|19|
|4.2 Module 1: Computer Vision System|19|
|4.2.1 Dataset Collection and Annotation|20|
|4.2.2 Model 1: Cucumber Segmentation Model|21|
|4.2.3 Quality Analysis: Curvature|24|
|4.3 Module 2: Pick & Place Robot Integration|26|
|**CONCLUSION**|**28**|
|**REFERENCES**|**29**|
|**STAKEHOLDER COLLABORATION INITIATIVE**|**30**|



## **LIST OF FIGURES** 

Figure 1: Custom Pick and Place Robot Developed by Robotedge AI Robotics Lab 

Figure 2: Waterfall Model 

Figure 3: System Design Flow Chart 

Figure 4: System Modules 

Figure 5: Segmentation Model Pipeline 

Figure 6: Detection Model Pipeline 

Figure 7: Segmentation Annotation in Roboflow 

Figure 8: Training Results for Cucumber Segmentation Model 

Figure 9: Result of Prediction Batches and Inference 

Figure 10: Results on Curvature Analysis on RGB Images 

Figure 11: Gazebo and RVIz simulation of robotic arm and environmental scenes 

Figure 12: Different pose of robotic arm from MoveIt motion planning 

Figure 13: Official Collaboration Letter 

Figure 14: First Meeting with Collaborator 

4 

## **LIST OF TABLES** 

Table 2.1: Literature Review 

Table 4.1: Hardware & Tools 

Table 4.2: Data Augmentation Parameters 

Table 4.3: Segmentation Model Training Parameters 

5 

## **GLOSSARY** 

ROS : Robot Operating System 

YOLO : You Only Look Once 

DOF : Degrees of Freedom 

HSV : Hue, Saturation, Value 

RGB : Red, Green, Blue 

CIELAB : CIE L*a*b* colour space 

ROI : Region of Interest 

RMS : Root Mean Square 

CV : Computer Vision 

mAP: Mean Average Precision 

6 

## **CHAPTER 1: INTRODUCTION** 

## **1.1 Background** 

In the post-harvest stage after the cucumbers are harvested, they need to be sorted by quality before they can reach the market. This process is currently performed manually where workers evaluate each cucumber based on three criteria which are: 

- **Body curvature:** Visually inspecting if  the cucumber is straight or crooked 

- **Surface coloring:** Evaluating skin tone on the cucumber surfaces 

- **Surface defects:** Checking for presence of rot or scarrings 

Once evaluated, cucumbers are assigned a grade and sorted into their respective baskets. However, this manual process leaves several operational gaps. First, different workers evaluate quality criteria differently meaning that the grading standard may differ from person to person due to differences in experience,  human judgment and fatigue factor. Second, the system relies only on physical sorting, meaning no real-time data logs are recorded. Farm managers have no digital record to track each grading factor that lead to the final assigned grade. 

To address these challenges, my project introduces a YOLO-based computer vision pipeline that detects, segments and grades cucumbers based on curvature, surface coloring and surface defects and then directs a 6-DOF robotic arm to place each cucumber in the correct sorting bin. All grading results and measurements are also logged to an analytics dashboard. 

## **1.2 Motivation** 

## **1.2.1 AI Vision and Computer Vision** 

I am motivated to implement AI vision model and computer vision because they can provide fast and objective analysis of surface area, curvature and color while generating explainable quantitative data and a traceable data trail for every item. This means grading results are consistent and every decision can be traced back to actual measurements. 

## **1.2.2 YOLO Model** 

Specifically on YOLOv11, I chose this deep learning model as it enables high-speed cucumber localization and ROI segmentation with high accuracy through a single-pass architecture suitable for industrial automation. It can also generate pixel-level segmentation masks for allowing precise isolation of the cucumber from the background and reducing the environmental noise during machine vision analysis. 

7 

## **1.2.3 Pick and Place Robot** 

To complement my grading system, I plan to use an automated pick and place robot.  The robot is developed by Robotedge AI Robotics Lab at Wisma R&D of Universiti Malaya and equipped with a 6-DOF robotic arm, a lifting mechanism, a gripper, a cutter and an Astra depth camera to support the sorting process. 

Figure 1: Custom Pick and Place Robot Developed by Robotedge AI Robotics Lab 

## **1.3 Problem Statement** 

The current cucumber sorting process relies on manual inspection which introduces two critical operational gaps: inconsistent quality grading and a complete lack of data tracking. Because workers evaluate produce based on subjective visual judgment, grading standards fluctuate between individuals leading to lack of uniformity in the final output. Furthermore, manual workflows capture no real-time data, leaving farm managers with no digital logs or traceability for produce quality. 

Despite significant advancements in computer vision for vegetables/fruits grading, there is still no unified system capable of grading multiple criterions including curvature, color and defects as grading factors. 

In this work, I aim to explore a YOLO-based computer vision pipeline integrated with a pick-and-place robotic system to provide a standardized grading benchmark for consistency and a data-rich environment for 100% produce traceability. 

8 

## **1.4 Scope & Assumptions** 

- Single-produce, lab-only system designed exclusively for specific species of cucumber processed one at a time in a controlled indoor lab environment with fixed camera position and consistent lighting. 

- Thresholds are calibrated and not standardized as curvature and color thresholds are set against human-labelled samples from the collaborator. They represent a working grading standard, not an official Malaysian Agriculture benchmark. 

- System performance is environment-dependent as model accuracy and grading consistency assume the deployment conditions match the training data similar to how real pipelines work. Outdoor use, different lighting or unseen cucumber species ( some cucumber species may have yellow parts ) will degrade results without recalibration. 

## **1.5 Objectives** 

The objectives of this project is: 

1. To develop an AI cucumber grading pipeline with YOLO and OpenCV from dataset preprocessing and annotation, followed by model trainings and multi-criteria analysis into an automated final grading system. 

2. To integrate a pick-and-place robotic mechanism that complements the grading system by executing precise sorting actions. 

3. To establish a controlled testing environment for model validation, evaluate system performance and implement an analytics dashboard. 

9 

## **CHAPTER 2: LITERATURE REVIEW** 

The table below shows the research papers that highlights their aim of the work, result and the gaps identified in the literature: 

|**Reference**|**Aim of Work**|**Result**|**Gap**|
|---|---|---|---|
|Liu et al.<br>(2024)|To build an automated<br>grader using MassNet (a<br>ResNet-based CNN) for<br>mass prediction and an<br>approximate circular fitting<br>method for shape<br>quantification.|MassNet achieved MAPE<br>3.9% and RMSE 6.7 g<br>versus<br>AlexNet/MobileNet/ResNet<br>and the integrated grader<br>reached a maximum capacity<br>of 2.3 t/hr with online<br>grading efficiency of 93%|Grades by<br>mass only;<br>Lacks color<br>analysis for<br>ripeness and<br>defect<br>detection.|
|Mia et al.<br>(2021)|To compare traditional<br>machine learning against<br>transfer learning<br>(MobileNetV2, Inception<br>V3, VGG16) for classifying<br>six cucumber diseases and<br>healthy plants.|MobileNetV2 achieved the<br>highest accuracy of 93.23%.<br>Random Forest was the<br>top-performing traditional<br>ML model with 89.93%<br>accuracy|Color analysis<br>used for<br>disease<br>segmentation<br>only and lack<br>of curvature<br>analysis|
|Sajad et al.<br>(2024)|To classify cucumbers into 3<br>classes (defective, curved,<br>sound) using a modified<br>CNN with GAP layer vs<br>InceptionResNetV2|Classification accuracy of<br>94.46% for the proposed<br>GAP model. Specifically for<br>the "Defect" class, the GAP<br>model achieved a precision<br>of 86.00% and a recall of<br>96.63%.|Lacks color<br>analysis for<br>ripeness and<br>no real-time<br>deployment|
|Liu et al.<br>(2025)|To improve YOLOv11n for<br>cucumber disease detection<br>under complex field<br>conditions using DCN, P2<br>prediction layer, TAL loss<br>and channel pruning<br>(CPBN)|mAP@50: 93.8% (+6.5%<br>over baseline YOLOv11n);<br>model size reduced by 3.87<br>MB; inference speed: 218<br>FPS|Disease<br>detection only,<br>no fruit-level<br>grading; Lacks<br>curvature and<br>color analysis;|



10 

|Nuraini et<br>al. (2023)|To develop a detection<br>model for six tomato<br>ripeness stages using Linear<br>Discriminant Analysis<br>(LDA) with CIELAB and<br>HSV color feature<br>extraction.|Overall accuracy achieved:<br>88.194% (classified as<br>"Good"). Lowest precision<br>in "Turning" class (82.609%)<br>and lowest recall in "Pink"<br>class (83.333%)|Not focused on<br>cucumbers;<br>Primarily<br>classifies skin<br>tone; Does not<br>analyse<br>curvature and<br>defect<br>detection.|
|---|---|---|---|
|Clement et<br>al. (2013)|To classify cucumbers by<br>length and curvature<br>establishing a central axis<br>line to determine bending<br>relative to length using a<br>snake (active contour)<br>algorithm|Active contour algorithm<br>proved effective, dropping<br>the classification error rate to<br>1% with zero "severe"<br>misclassifications,<br>significantly outperformed<br>the "ellipsoid<br>approximation" method<br>tested.|Lacks color<br>analysis for<br>ripeness and<br>defect<br>detection.|
|Paewboontr<br>a et al.<br>(2024)|To identify and classify<br>multi-scale skin defects<br>(Acceptable vs. Damaging)<br>using YOLOv5 and Mask<br>R-CNN with Anchors<br>Optimization.|F1-Score (Defects) of 0.6324<br>(YOLOv5) vs. 0.5101 (Mask<br>R-CNN).  YOLOv5<br>(0.0957s) was 1.49x faster<br>than Mask R-CNN|Not focused on<br>cucumber.<br>Only focused<br>on defect<br>segmentation<br>on apple skins.|
|Graham et<br>al. (2022).|Analyze and compare<br>different 3D vascular<br>tortuosity metrics to<br>establish a benchmark<br>measure that correlates<br>highest with low<br>time-averaged wall shear<br>stress (TAWSS)|RMS-curvature<br>demonstrated a statistically<br>significant correlation with<br>low TAWSS. (p = 0.002).<br>The metric  accurately<br>captures the real geometric<br>bends that change blood<br>flow.|RMS curvature<br>metric is used<br>for medical<br>imaging but<br>not applied on<br>agriculture.|



Table 2.1: Literature Review 

Based on my literature review, the overall gap identified across all reviewed papers is the lack of multi-criteria fusion. Each existing work addresses only one quality criterion and does not combine curvature, color and defect analysis into a unified grading system. 

11 

## **CHAPTER 3: METHODOLOGY, REQUIREMENTS & ANALYSIS AND** 

## **DESIGN** 

## **3.1 Research Methodology** 

Figure 2: Waterfall Model 

I chose the Waterfall Model methodology for this project which is a process where each phase must be completed before the next begins. This is suitable for this project because each stage depends on the one before it before I can move on. The segmentation dataset must be collected before the model can be trained. The trained model must be validated before the quality analysis modules can be integrated. The complete pipeline must be working before the robotic arm integration can be built on top of it. This flow allows more structured steps and prevents the execution from being messy. Since each step has a clear input and output, I believe this method is an excellent fit. 

At the beginning of this project, I identified both functional and non-functional requirements through discussions with project stakeholders. The related literature was then reviewed to inform design decisions and justify the choice of methods. I then proceeded to the system design phase, where the three modules were defined and the system architecture was visualised using flowcharts. Currently, I am in the implementation phase. Module 1 (the computer vision pipeline) has been developed and partially validated, with the segmentation model trained and the curvature and color analysis modules implemented. Module 2 (robotic arm integration) is being simulated in Gazebo and MoveIt. Module 3 will be started on the Testing phase and once all requirements and evaluation criteria have been met, it proceeds to the development phase for collaborator use. 

12 

## **3.2 Requirements** 

## **3.2.1 Functional Requirements** 

- The system must display segmentation masks and perform ROI cropping to isolate the cucumber when detected. 

- The system must display bounding boxes detection to identify the presence of rot and scars. 

- The system must display the curvature result of the cucumber to determine if it is straight, slightly curved, or crooked. 

- The system must display the color distribution result with color space to detect yellowish or green skins. 

- The system must display the assigned grade, timestamp and grading reasons (quantitative data) to the analytics dashboard for real-time logging and export. 

## **3.2.2 Non-functional Requirements** 

- The system must achieve at least a 80% grading accuracy when compared against manual grading. 

- The system must achieve a mAP@50 of at least 85% for the whole-body cucumber segmentation 

- The system must achieve a mAP@50 of at least 75% for surface defects (rots and scars) 

- The system must be able to calculate and output the 6-DOF sorting actions within 15 seconds after grading. 

13 

## **3.3 Analysis & Design** 

Figure 3: System Design Flow Chart 

Figure 4: System Modules 

14 

The system is divided into three modules: a computer vision system (Module 1), a pick and place robot integration module (Module 2) and a system testing and evaluation module (Module 3). Figure 3 shows the overall system flowchart and Figure 4 shows the three modules. 

The process begins when a cucumber is placed on the tray. The camera scans the environment and the captured image is fed into the YOLOv11 segmentation model. If a cucumber is detected, the system crops the region of interest (ROI) for that cucumber. Three analysis steps then run in sequence/parallel on the cropped image such as defect detection, curvature analysis and color analysis. The results of these steps three are passed to a rule-based grading module which assigns a final grade of A, B or C. The grade then triggers two outputs that is the robotic arm is instructed to pick and place the cucumber into the correct bin and the grade along with the timestamp and quantitative measurements are sent to the analytics dashboard for logging. The cycle then repeats for the next cucumber. 

## **3.3.1 Module 1: Computer Vision System** 

## **YOLOv11 Cucumber Segmentation Model** 

Figure 5: Segmentation Model Pipeline 

The segmentation stage uses a YOLOv11 segmentation model to detect and isolate individual cucumbers on the sorting tray and serves as the robot's perception. A pixel-level mask for each individual cucumber is required so that the analysis modules can evaluate each cucumber separately. The model then outputs a segmentation mask and performs ROI cropping for any detected cucumber and the cropped ROI is then passed to the quality analysis stage. 

The pipeline for building this model follows five step which are image acquisition from multiple, image annotation using polygon masks in Roboflow, image augmentation using Ultralytics built-in augmentations, model training with YOLOv11-seg and integration into ROS node. 

15 

## **YOLOv11 Defect Detection Model** 

Figure 6: Detection Model Pipeline 

The defect detection stage uses a YOLOv11 detection model to identify the presence of rots and scars on the cucumber surface. The model outputs bounding boxes around detected defects which indicate the location and approximate size of each defect on the surface. 

The pipeline for this model follows five steps which are image acquisition from Google Images and Mendeley Data, image annotation using bounding boxes in Roboflow, image augmentation using Ultralytics built-in augmentations, model training with YOLOv11 and integration into ROS node. 

16 

## **Quality Analysis** 

The quality analysis stage takes the ROI cropped image from the segmentation model and runs it through three sub-modules which are defect detection, curvature analysis and color analysis. 

For curvature analysis, the binary mask from the segmentation model is reduced to a single-pixel-width centreline using skeletonization. The longest path through the skeleton is extracted to ignore any spurs caused by surface bumps or mask noise. The two endpoints of this path define the chord which is the straight line from one end of the cucumber to the other. For each point on the spine, the perpendicular distance to the chord is computed using the cross product method and the Root Mean Square (RMS) of all these distances is calculated. This RMS value is then normalised by the chord length to produce a ratio to make it scale-invariant. The ratio increases as the crookedness of the cucumber body increases. The cucumber is then classified as straight, slightly curved, or crooked based on ratio thresholds. 

For color analysis, the module uses OpenCV color spaces (HSV and CIELAB) to analyse the cucumber surface. HSV is used because it separates the hue channel from brightness which makes the classifier more robust to shadows and lighting variations from the camera. The module computes the ratio of yellowing hues area within the cucumber ROI and uses this ratio to assign a color grade. 

For grading classification, the outputs from all three sub-modules are combined using rule-based grading logic. A final grade of A, B or C is assigned based on which criteria are met. The grade is recorded alongside other measurements for traceability. 

## **3.3.2 Module 2: Pick & Place Robot Integration** 

Module 2 complements the grading pipeline by enabling automated pick-and-place sorting. The integration follows four stages: 

1. First, the cucumber is placed on a tray for localised detection via the Astra camera. 

2. Then, the computer vision system translates the localisation coordinates into 6-DOF positioning data to control the robotic arm precisely for the pick after grading. 

3. The pick-and-place arm executes the sort based on the assigned grade. 

4. The cucumber is placed into the correct basket ensuring the physical sort matches the pipeline grade. 

The integration is built on ROS 2. The vision pipeline runs as a ROS 2 node that publishes the grading result and cucumber position after each detection. The arm controller runs as a separate ROS 2 node that subscribes to those results and executes the pick and place movement. 

17 

## **3.3.3 Module 3: System Testing & Evaluation** 

Module 3 involves evaluating the system as a whole, which includes: 

- **Environment Setup:** The experiment is carried out with cucumbers of different conditions such as defective cucumbers (rotten and scarred), cucumbers of different curvature levels (straight, slightly curved and crooked) and cucumbers of different coloring (green and yellowing). 

- **System Testing:** The accuracy of cucumber segmentation model, defect detection model, curvature and coloring analysis are tested here. The latency of the system is also tested. 

- **Dashboard:** An analytics dashboard is implemented for data logging, displaying the assigned grade, timestamp and quantitative grading data for each cucumber. 

- **User Acceptance Test (UAT) :** UAT is carried out with the stakeholder. Feedback from the stakeholder is collected for further improvement of the system 

18 

## **CHAPTER 4: TECHNICAL IMPLEMENTATION** 

## **4.1 Hardware & Tools** 

The hardware used in this project is a custom robot developed by the Robotedge AI Robotics Lab located at Wisma R&D, Universiti Malaya. It is equipped with: 

- A 6-DOF robotic arm with a gripper for pick-and-place mechanism 

- An Astra RGB-D depth camera for capturing both colour images and per-pixel depth data 

|**Category**|**Tool / Framework**|
|---|---|
|Operating System|Linux (Ubuntu)|
|Robot Development Framework|ROS 2|
|Programming Language|Python, Javascript, C++|
|Script Development IDE|Visual Studio Code|
|Model Training|Lightning AI|
|Image Annotation & Preprocessing|Roboflow, Segment Anything Model (SAM)|
|Detection & Segmentation Model|YOLOv11 (Ultralytics)|
|Vision Libraries|OpenCV|
|Database|PostgreSQL|
|Backend API|Node.js|
|Dashboard|React.js / Streamlit|
|Simulation Tools|Gazebo, RVIZ, MoveIt 2|



Table 4.1: Hardware & Tools 

19 

## **4.2 Module 1: Computer Vision System** 

## **4.2.1 Dataset Collection and Annotation** 

Three image sources were used for this project. Using multiple sources ensures the dataset covers a wide range of cucumber varieties, lighting conditions and camera angles, which helps the model generalise better. 

For the cucumber segmentation model, images were collected from the Roboflow public dataset (1381 images). For the defect detection model, images of rot on cucumbers were collected from Mendeley Data (160 images) and images of scarring on cucumbers were self-collected from Google Images, forums and articles (118 images). 

The cucumber segmentation dataset was annotated in Roboflow using SAM3-assisted RLE masks. SAM3 (Segment Anything Model) was used to assist and fasten up the annotation process by automatically generating mask proposals for each cucumber which were then reviewed and corrected by me where needed. A total of 1381 cucumber images covering different angles, lighting conditions and cucumber shapes were annotated with a single label: cucumber. 

Figure 7: Segmentation Annotation in Roboflow 

For the defects segmentation model, I have yet to complete the full segmentation for all images as particularly, scars, annotations can be really complex due to its inconsistent shaping and lighting. Even with the assistance of Roboflow SAM3 assist feature, this can take time to complete annotation and consistency is also an important factor to consider to ensure high quality dataset.  Also, I focused on optimizing the performance for my cucumber segmentation model to ensure better pixel-mask performance as this is the most crucial part in order for my other sub-modules to work well. 

20 

## **4.2.2 Model 1: Cucumber Segmentation Model** 

## **Image Preprocessing** 

Several preprocessing steps were applied to the cucumber segmentation dataset. The images were split into a 70:20:10 ratio for training, validation and testing sets. All images were auto-oriented and resized to 640x640 using Roboflow built-in feature. Data augmentation was applied using the Ultralytics library to simulate different lighting conditions, cucumber orientations and camera distances that the model may encounter in real deployment. The augmentation parameters used are: 

|**Category**||**Parameter**|**Description**|
|---|---|---|---|
|Image Mixing &<br>Cutting||close_mosaic=20|Turns off 4-image blending for the last 20 training<br>rounds so the model learns from normal images|
|||copy_paste=0.3|30% chance to copy an object from one image and paste<br>it into another|
|||mixup=0.15|15% chance to blend two images together like a<br>transparent overlay|
|Color & Light<br>Changes||hsv_h=0.015|Slightly shifts image colors (Hue)|
|||hsv_s=0.7|Changes color intensity, making them more vivid or<br>washed out (Saturation)|
|||hsv_v=0.4|Changes brightness, making images lighter or darker<br>(Value)|
|Position & Size<br>Changes||degrees=0.1|Rotates the image randomly by up to 10 degrees.|
|||scale=0.5|Zooms in or out randomly by up to 50%.|
|Mask Settings||mask_ratio=2|Shrinks mask sizes to save computer memory.|
|||overlap_mask=Fal<br>se|Keeps overlapping object boundaries separate instead of<br>blending them.|



Table 4.2: Data Augmentation Parameters 

21 

## **Model Training** 

The preprocessed dataset was extracted from Roboflow into COCO format. The YOLOv11-seg (small) model was trained for 250 epochs using the preprocessed dataset on a GPU-accelerated environment via Lightning AI. The table below shows the training parameter for the segmentation model 

|**Parameter**|**Value**|**Rationale**|
|---|---|---|
|epochs|300|Upper bound for training; early stopping set to terminate<br>earlier if needed|
|imgsz|960|Higher resolution than the default 640 to preserve fine<br>cucumber shape details for accurate segmentation|
|batch|8|Constrained by GPU memory; sufficient for stable gradient<br>updates|
|patience|40|Early stopping tolerance — training will stop if mAP does not<br>improve for 40 consecutive epochs|
|cos_lr|True|Cosine learning rate schedule gradually reduces the learning<br>rate, helping the model converge smoothly rather than<br>overshooting|
|device|0|Use the first GPU|
|seed|0|Fixed random seed for reproducibility|



Table 4.3 Segmentation Model Training Parameters 

22 

Figure 8: Training Results for Cucumber Segmentation Model 

From the validation result, the cucumber segmentation model achieved a **mAP@50 of 0.953** and a **mAP@50-95 of 0.859** which significantly exceeds the 85% for NFR-2. 

The validation loss drops and mirrors the training loss with no upward spikes detected which confirms that the model did not overfit to the training data. The sharp drop in train/seg_loss in the final epochs is where extreme augmentations are turned off ( an ultralytics feature ) to allow the model to fine-tune on actual images and minimizes error rates. Both mAP curves show a steep and fast initial ascent followed by a smooth plateau, which indicates good convergence. The figure below shows the results of the model running on inference. 

Figure 9: Results of Prediction Batches and Inference 

23 

## **4.2.3 Quality Analysis: Curvature** 

The curvature analysis module processes the binary mask output from the YOLO segmentation model and computes a scale-invariant ratio. This ratio represents how much the cucumber bends relative to its own length so it works consistently regardless of the size of the cucumber in the image. The implementation follows five step: 

## **Step 1: Input from Segmentation Model** 

A binary mask is a specialized image or data array where every pixel or value is restricted to one of exactly two states, typically represented by 0 (black/background) and 1 (white/foreground). The binary mask can be extracted directly from the YOLO segmentation output, which reduces any extra code to postprocess the cropped ROI into binary mask. In YOLO, the cucumber masks is set as True (foreground) and the rest of the pixels within the bounding box is set as False (background) 

## **Step 2: Skeletonization** 

Next, the binary mask is skeletonized using skimage library until it’s reduced into a 1-pixel width morphology. Then, from the skeleton, we extract the longest skeleton path. 

## **Step 3: Chord Length Computation** 

From the skeleton, we extract skeleton endpoints by taking the first and last points within the path array and compute chord length with Euclidean Distance formula. 

24 

## **Step 4: RMS Deviation Calculation** 

RMS Deviation formula measures how far the cucumber's skeleton deviates from a perfectly straight line (the chord). For every point on the skeleton, its perpendicular distance to the chord is measured. These distances are then squared, averaged and square-rooted. The result is then normalized by the chord length to produce a scale-independent ratio, so a small and a large cucumber with the same shape receive the same score. 

The perpendicular distance from each skeleton point to the chord line is computed using the formula: 

The RMS deviation is then: 

Then, the result of RMS is normalized using the chord length. The reason chord length is needed is because a longer cucumber with the same crookedness with a shorter one would produce a higher deviation value making it hard to determine the exact threshold. Therefore, normalization would make the analysis more scale-invariant. 

25 

Figure 10: Results on Curvature Analysis on Top-view Images 

## **4.3 Module 2: Pick & Place Robot Integration** 

## **Robotic Arm Simulation** 

The robotic arm integration has been designed and simulated using Gazebo, RVIZ and MoveIt for motion planning. The simulation allows the pick-and-place movement to be tested and verified before running it on the physical robot 

The simulation is launched using: 

## **ros2 launch agrobot_moveit_config gazebo.launch.py** 

Figure 11: Gazebo and RVIz simulation of robotic arm and environmental scenes 

26 

Within this simulation, I have also added scenes / physical objects such as a table and boxes in a fixed position. This allows me to address another challenge which is collision handling. By adding objects to mimic real setup, the MoveIt planning can help to plan a more safer trajectory to prevent the robotic arm from hitting other objects / its part. 

The grading, picking and sorting movement sequence is then executed by running this ros 2 script: 

## **ros2 run agrobot_scene pick_place --bin a** 

The argument --bin a, --bin b or --bin c determine which grade bin the arm should sort the cucumber into. The robot arm simulates a full pick-and-place cycle across six poses: **Rest, Grading, Picking, Sort Grade A, Sort Grade B and Sort Grade C** . These pose joints are set using MoveIt and converted into C++ scripts in order to run the sorting simulation. The simulation verifies that each grade output correctly triggers the corresponding arm movement to the right bin. 

Figure 12: Different pose of robotic arm from MoveIt motion planning 

The physical robot integration, including hand-eye calibration between the Astra camera frame and the robot base frame and end-to-end cycle time measurement, is the primary engineering task for FYP 2. 

27 

## **CONCLUSION** 

This project aims to automate the cucumber grading and sorting process using a YOLO-based computer vision pipeline integrated with a 6-DOF pick-and-place robotic arm. The pipeline evaluates cucumbers based on three quality criteria which are curvature, surface coloring and surface defects. These are the same three criteria that human workers use in manual grading but the system applies them consistently and records digitally. The results from all three criteria are fused by a rule-based grading module that assigns a final grade of A, B or C. Grades and measurements are logged to an analytics dashboard to provide 100% traceability. 

In FYP 1, significant progress has been made on Module 1. The cucumber instance segmentation model has been trained and validated and achieved a mAP@50 of 0.953 which is significantly above the 85% non-functional target. The curvature analysis module is fully implemented and working. For Module 2, the robotic arm integration has been designed in ROS 2 and the full pick-and-place sequence is currently being simulated in Gazebo, RVIZ and MoveIt. Future work in FYP 2 will focus on training and validating the defect detection model, adding the color analysis sub-module, calibrating all grading thresholds against human-labelled cucumber samples and completing the physical robotic arm integration and conducting a full evaluation against all requirement 

28 

## **REFERENCES** 

[1]  Liu, F., Zhang, Y., Du, C., Ren, X., Huang, B., & Chai, X. (2024). Design and experimentation of a machine vision-based cucumber quality grader. Foods, 13(4), 606. https://doi.org/10.3390/foods13040606 

[2] Mia MJ, Maria SK, Taki SS, Biswas AA. Cucumber disease recognition using machine learning and transfer learning. Bull Electr Eng Inf 2021;10(6):3432–43. 10.11591/eei.v10i6.3096 https://doi.org/10.11591/eei.v10i6.3096 

[3] Golzar, Sajad & Bagherpour, Hossein & Parian, Jafar. (2024). A New Method to Optimize Deep CNN Model for Classification of Regular Cucumber Based on Global Average Pooling. Journal of Food Processing and Preservation. 2024. 10.1155/2024/5818803. https://doi.org/10.1155/2024/5818803 

[4]  Liu, J., Wang, X., Chen, Q., Yan, P., & Liu, X. (2025). Deep learning method for cucumber disease detection in complex environments for new agricultural productivity. BMC Plant Biology, 25, 888. https://doi.org/10.1186/s12870-025-06841-y 

[5] Nuraini, R., Soares, T., Dayurni, P., & Mulyadi, M. (2023). Tomato Ripeness Detection Using Linear Discriminant Analysis Algorithm with CIELAB and HSV Color Spaces. Building of Informatics, Technology and Science (BITS), 5(2), 523−531. https://doi.org/10.47065/bits.v5i2.4192 

[6] Clement, Javier & Novas, Nuria & Gazquez Parra, Jose & Manzano-Agugliaro, Francisco. (2013). An active contour computer algorithm for the classification of cucumbers. Computers and Electronics in Agriculture. 92. 75–81. https://doi.org/10.1016/j.compag.2013.01.006 

[7]  Paewboontra, W., & Nimsuk, N. (2024). Detecting multi-scale rose apple skin and defects using instance segmentation with anchors optimization. IEEE Access, 12, 138789–138800. https://doi.org/10.1109/ACCESS.2024.3463733 

[8] Kashyap, V., Gharleghi, R., Li, D. D., McGrath-Cadell, L., Graham, R. M., Ellis, C., Webster, M., & Beier, S. (2022). Accuracy of vascular tortuosity measures using computational modelling. Scientific reports, 12(1), 865. https://doi.org/10.1038/s41598-022-04796-w 

29 

## **STAKEHOLDER COLLABORATION INITIATIVE** 

## Figure 13: Official Collaboration Letter 

30 

Figure 13 (Continued) 

31 

Figure 13 (Continued) 

32 

Figure 14: First Meeting with Collaborator 

33 

