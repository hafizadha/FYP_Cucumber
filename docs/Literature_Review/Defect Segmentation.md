Received 30 July 2024, accepted 12 September 2024, date of publication 19 September 2024, date of current version 3 October 2024. _Digital Object Identifier 10.1109/ACCESS.2024.3463733_ 

## Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation With Anchors Optimization 

## WILASINEE PAEWBOONTRA ©© AND NITIKARN NIMSUK 

Department of Electrical and Computer Engineering, Faculty of Engineering, Thammasat School of Engineering, Thammasat University, Pathum Thani 12120, Thailand 

Corresponding author: Nitikarn Nimsuk (nsnitikarn@engr.tu.ac.th) 

This work was supported by funding from the Faculty of Engineering, Thammasat University. 

- **ABSTRACT** Skin defects significantly impact the quality of rose apples. The presence of damaging defects, such as holes, rot, or piercing marks in exported products can negatively impact customer trust. In addition, the products are further graded based on the total area occupied by acceptable defects such as scratches, rubbing, and shallow scars. This study investigated the application of instance segmentation network, specifically single-stage and two-stage approaches, for detecting the areas of rose apple skin and surface lesions. The surface defects were divided into two classes including acceptable and damaging defects. For improving networks capability, anchor boxes were optimized for detecting multi-size rose apple skin and defects. Additionally, the both instance segmentation networks were further adjusted their network size. The results revealed that optimizing anchor boxes based on training data distribution led to significant improvement in detection performance for both single-stage and two-stage networks, compared to K-means clustering approach. In contrast, adjusting the network size had a less pronounced impact. Finally, YOLOv5 with optimized anchor boxes significantly increased the F1-score of detecting defects by 23.98%. However, this trade-off with the lower skin detection F1-score only by 5.41%, compared to Mask R-CNN. Furthermore, YOLOv5 demonstrated greater robustness compared to Mask R-CNN in distinguishing between objects with visual characteristics that resemble defects, such as brightness, shadow, and skin texture. The outcomes provided strong evidence that YOLOv5 offers superior efficiency in detecting multi-scale objects, despite having a network size and inference time that are 1.89 and 1.49 times smaller, respectively, compared to Mask R-CNN. 

**INDEX TERMS** YOLO, Mask R-CNN, defect detection, instance segmentation, anchor optimization. 

National Bureau of Agricultural Commodity and Food Standards Ministry of Agriculture and Cooperatives of Thailand established a standard for rose apple [2]. 

## **I. INTRODUCTION** 

Rose apple is the significant Thailand commercial fruit in foreign markets. The rose apple’s primary export destinations include China, Vietnam, Indonesia, Japan, and Hong Kong [1]. The suspension of rose apple exports from Thailand to China serves as a pertinent example highlighting the significance of rose apple quality standards. Several factors, including climate conditions, fruit fly infestation, and farm size, can contribute to a decline in rose apple quality. This, in turn, can lead to a decrease in consumer confidence of rose apple’s product. For improving the product quality, the 

Skin imperfections are a significant aspect of rose apple quality assessment. Rose apple defects have various types such as bite marks, pierce marks, holes, defect marks, heavy scratches, bruised mark, broken mark, rotten, striped mark, and slight scratch mark. But the slight scratch mark is the only defect type which can be accepted to export to China [1]. Furthermore, rose apples are classified quality grade into three classes such as extra class, class I, and class II. The quality grade is classified by rose apple shape, color, and percentage of scratches, rubbing and shallow scars defects area [2]. The development of an automated system for the 

The associate editor coordinating the review of this manuscript and approving it for publication was Wai-Keung Fung © . area 

2024 The Authors. This work is licensed under a Creative Commons Attribution-NonCommercial-NoDerivatives 4.0 License. For more information, see https://creativecommons.org/licenses/by-nc-nd/4.0/ 

138789 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

precise identification and classification of lesion type and area would significantly enhance the efficiency of rose apple quality grading. 

Nowadays, deep learning technology is widely applied in the agricultural field. The applications are developed for harvesting, quality detection, and disease detection. Deep learning algorithms which are popularly used in computer vision tasks including Convolutional Neural Network (CNN), object detection, and instance segmentation. 

The tasks which focus only on prediction of result per image utilize basic CNN. Ritharson et al. [3] customized VGG-16 for classifying nine different rice leaf diseases. EfficientNetB4 achieved the best accuracy for filtering tomatoes which have external defects from ones that are healthy [4]. Paul et al. [5] proposed custom CNN architecture for classifying tomato leaf disease. The custom model achieved superior accuracy in comparison to pre-trained architectures such as VGG16 and VGG19. Upadhyay and Gupta [6] improved ResNeXt for detecting three fungal diseases in apple crops. Fruits grading system for apple, banana, and orange was developed from CNN-based network [7]. 

Object detection is applied to localize and predict multiple objects in single image. The approach provides results as bounding boxes of detecting objects and their prediction class. YOLO architectures are widely applied for this task due to their performance in detection and inference speed. Apple, banana, orange, and tomato were identified and detected their quality by using YOLOv5 [8]. YOLOv5 was also employed to inspect crop diseases of pepper, eggplant, potato, and tomato [9]. Yao et al. [10] proposed kiwi flaw detection system based on improving YOLOv5. Spatial pyramid pooling and swish activation function were applied with YOLOv3 for improving apple quality detection. The augmented model detected normal apple, damaged, and red delicious apple better than traditional YOLOv3 and YOLOv4 [11]. A modified YOLOv7 with convolutional block attention module was proposed to detect papaya diseased flaw [12]. 

Instance segmentation refines object detection results by delineating the exact pixel-wise extent of the object, rather than relying solely on bounding boxes. Zhao et al. [13] proposed one-stage instance segmentation model for detecting peach ripeness stages. The proposed model outperformed in prediction and inference time from Mask R-CNN. A combination of BiSeNet V2 and pruned YOLOv4 was proposed for grading apples by localizing their defect areas. BiSeNet V2 was initially applied to segment defect regions and was then further improved the detection by pruned YOLOv4 [14]. Mask R-CNN has been employed in various agricultural applications, including the detection and segmentation of ripeness, quality, and disease. Macías-Macías et al. [15] applied the approach to detect multiple table olives ripeness and their damage in single image. While Uğuz et al. [16] leveraged this for citrus disease identification. Additionally, Afzaal et al. [17] utilized Mask R-CNN for strawberry disease segmenting under complex background conditions. 

The tasks which only focused on fruit surface defects detection based on deep learning approach were summarized in Table 1. Moreover, the approach also applied to localize 

defects or lesions in others domain tasks as shown in Table 2. Both tables demonstrate that the approach, including YOLO and Mask R-CNN architectures achieved high performance in these implementations. 

The unique challenges of rose apple defect detection arise from their fragile and shiny surfaces, which can result in false positives (e.g., brightness, shadow, and skin texture resembling defects) and false negatives (e.g., defects obscured by brightness). Additionally, it is difficult to control the environment to capture proper images. The significant variation in the size of rose apples and their defects presents another challenge. Due to the powerful capabilities of instance segmentation, this approach was implemented in this study to detect multi-scale objects, including the rose apple skin and its surface defects, at the pixel level. The defects were classified into acceptable and damaging categories. Both single-stage and two-stage instance segmentation approaches were employed. To improve the detection of varying-sized rose apple objects, anchor box size optimization was utilized. This technique involved adjusting the anchor box sizes within a relevant range based on the distribution of rose apple object sizes. The aim of this study was to develop a rose apple quality and grading inspection system. The detection and segmentation results can further be applied to sort high-quality products and classify product grades based on their area ratios. 

## **II. MATERIALS AND METHODS** 

## _A. DATA COLLECTION_ 

Rose apple images were acquired under controlled lighting conditions to mitigate the challenges posed by their thin and shiny surfaces. The surfaces are highly sensitive to brightness variations, which can lead to the extensive generation of false positive defect detections or the masking of actual defects. 

The dataset contained all sides of rose apples images with both defective and fresh skin conditions. The defects consisted of acceptable defects such as slight scratches, rubbing, and shallow scars, as well as damaging defects such as bruising, rotting, cracking, and heavy scratches, as illustrated in Fig. 1. A total of 917 captured rose apple images were randomly partitioned into training, validation, and test sets using an 80:10:10 split ratio. For preventing overfitting issue, augmentation methods including vertical flip, horizontal flip, and brightness adjustments were applied to increase the amount of training data as shown in Table 3. An example of the augmentation techniques is demonstrated in Fig. 2. Then, all images were manually labelled with segmentation polygons of skin, acceptable defects, and damaging defects with VIA image annotator (VIA) as shown in Fig. 3 

## _B. INSTANCE SEGMENTATION_ 

Instance segmentation networks extend object detection by providing pixel-wise segmentation of each object’s area. These networks can be categorized into single-stage and twostage approaches. Single-stage networks, such as the YOLO architectures, offer fast inference speeds. In contrast, twostage networks, such as Mask R-CNN, are well-known for their precise segmentation capabilities. 

138790 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**TABLE 1.** Literature of defects detection on fruit surface. 

**FIGURE 1.** Illustration of rose apples with fresh skins, damaging defects, and acceptable defects. 

## 1) YOLOv5 INSTANCE SEGMENTATION 

The You Only Look Once (YOLO) algorithm is a single-stage object detector, capable of performing both object classification and localization simultaneously. This approach 

offers faster inference times compared to a two-stage object detector, making it suitable for real-time applications. The network architecture typically comprises three main components including backbone, neck, and head. The backbone, 

138791 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**TABLE 2.** Literature of defects or lesions detection. 

often a pre-trained CNN, extracts image features. These extracted features are then enhanced by the neck layers. Finally, the head layers receive these feature maps and predict object bounding boxes and their corresponding categories. 

In YOLOv5 network, the backbone architecture is CSPDarknet53 which incorporates the Cross Stage Partial Network (CSPNet) into Darknet53 architecture originally used in YOLOv3. CSPNet improves network gradient flow by dividing the feature maps of the base layer into two sections and then merging these features through a cross-stage 

hierarchy [32]. This strategy enhances feature extraction, leading to better detector accuracy. Additionally, it improves the network’s inference speed, making YOLOv5 both more accurate and faster compared to the previous version. The CSP approach is further extended within the neck layers by incorporating the Path Aggregation Network (PAN). Additionally, the layers utilize Spatial Pyramid Pooling Fast (SPPF) which improved the Spatial Pyramid Pooling (SPP) computational speed. The YOLOv3 head is employed in the detection layers [33]. The layers compose of three prediction heads for detecting multi-scale fused features. Three anchor 

138792 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

groups including small, medium, and large are defined to generate candidate objects in each prediction head. 

The segmentation task is split into two parallel tasks. The first task leverages the FCN based approach termed Protonet to generate _k_ prototype masks with the same size as the input image [34]. The Protonet is connected to the tail of the neck layers for generating high-quality masks. Concurrently, the second task predicts _k_ mask coefficients in parallel branch from the typical prediction heads. After that, the redundant coefficients are filtered with NMS. The outputs from both tasks are combined to generate the final masks. The masks are cropped with their predicted bounding box during evaluation phase and with ground-truth box during training phase. Following confidence score thresholding, only masks exceeding a predefined threshold (0.1) are retained as the final segmentation outputs. 

In this research, the k value was set to 32, as per the default network configuration. The other hyperparameters were configured as follows: optimizer (SGD), learning rate (0.01), batch size (32), and object loss (0.1). YOLOv5l was initially employed to optimize anchor box dimensions due to its default depth and width multiplier of 1.0, providing a baseline for comparison. The overall YOLOv5 segmentation procedure is displayed in Fig. 4. 

## 2) MASK R-CNN 

He et al. [35] proposed Mask R-CNN, a two-stage object detector that extends conventional object detection such as Faster R-CNN by adding a mask prediction branch. In the first stage, bounding boxes which are possible to locate objects are explored. Initially, the backbone or CNN network such as ResNet50 and ResNet101 extracts features from an entire image. Additionally, the FPN is employed with the backbone network for increasing multi-scale object detection performance [36]. The extracted features are subsequently fed into Region Proposal Network (RPN) to classify object regions generated by anchor boxes. Bounding boxes regression is utilized to refine the position, and Non-Maximum Suppression (NMS) is employed to eliminate redundant bounding boxes. 

## _C. ANCHORS OPTIMIZATION_ 

Anchor boxes are predefined boxes with various width and height scales. These boxes are utilized to detect regions which possible to be objects in image feature maps. Defining optimal anchor box sizes can more accurately detect target objects. Anchor boxes should represent the size of target objects. For example, if the dataset contains only small objects, the anchor box sizes should be small. Conversely, if most objects in the dataset are large, the anchor boxes should be defined as large sizes. To effectively detect objects of varying sizes, anchor boxes with a range of dimensions, from small to large, are employed. These anchor box sizes should be determined based on the distribution of object sizes found in the ground-truth bounding boxes of training data. In this research, anchor box sizes were selected based on the distribution of ground-truth box widths and heights from the training data. From Fig. 6 and Table 4, it is shown that the box widths and heights of defect objects mostly varied from 4 to 200 pixels, while the sizes of rose apple skin objects ranged from 200 to 300 pixels. Additionally, most objects had widths and heights below 100 pixels, as shown in Fig. 7 and Fig. 8. 

The anchor boxes were configured differently in each network. YOLOv5 employed nine anchor boxes and anchor scale threshold. The anchor scale threshold is utilized for assessing the compatibility between an anchor box and a ground-truth label. Anchor boxes within a specific range relative to the ground-truth label, as determined by the threshold, are considered suitable candidates for object detection. While Mask R-CNN employed fifteen anchor boxes which include five different width scales and three distinct height aspect ratios. From the training data distribution details, the anchor boxes width and height which range from 4 to 300 pixels were randomly selected for finding the optimal anchor size. As shown in Table 5, experiments were conducted using each defined anchor box and scale thresholds of 4 (default) and 5 in YOLOv5. Mask R-CNN was configured with 5 anchor widths as detailed in Table 6, and employed default height aspect ratios of 0.5, 1, and 2. 

In the second stage, RoIAlign layer is utilized to normalize the candidate regions to a fixed features size. These fixed-size features then are forwarded to fully connected layers for classifying object class and refining bounding box positions. In parallel, the features are fed into Fully Convolutional Network (FCN) to predict areas in pixel-level. The Mask-RCNN process is demonstrated in Fig. 5. 

The network hyperparameters were configured differently from YOLOv5 due to the network architecture and its limitations. The hyperparameters included: optimizer (SGD), learning rate (0.001), batch size (1), detection min confidence (0.1), confidence threshold (0.1), and RPN anchor stride (1). To isolate the impact of anchor box design, ResNet50 was selected as the backbone network for the initial phase due to its computational efficiency compared to ResNet101. This choice enabled rapid experimentation and iterative refinement of anchor box parameters without the computational overhead of a larger backbone. 

**FIGURE 2.** Augmentation methods demonstration. 

In addition, K-means clustering approach, which has been widely utilized for defining anchor boxes [37], [38], [39], [40], [41], [42], was employed to compare performance results with the selected anchor boxes. 

138793 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**TABLE 3.** The number of objects in training, validation, and test datasets before and after applying augmentation methods. 

**TABLE 4.** Training data anchor boxes width and height statistics. 

**TABLE 5.** Width and height of YOLOv5 anchor boxes setting. 

**FIGURE 3.** The segmentation labels Illustration. 

YOLOv5 employs depth and width multiplier for adjusting network size. The variations include YOLOv5n (depth: 0.33, width: 0.25), YOLOv5s (depth: 0.33, width: 0.5), YOLOv5m (depth: 0.67, width: 0.75), YOLOv5l (depth: 1.0, width: 1.0), and YOLOv5x (depth: 1.33, width: 1.25). These models share the same architecture while varying in size through adjustments in the multipliers. 

**TABLE 6.** Mask R-CNN anchor width setting. 

In Mask R-CNN, the network size depends on the backbone network. For instance, the ResNet50 backbone is smaller in size compared to the ResNet101 backbone. In this experiment, the detection performance of YOLOv5n, YOLOv5s, YOLOv5m, and YOLOv5x was compared against the baseline network YOLOv5l. Concurrently, Mask R-CNN with a ResNet101 backbone was benchmarked against the performance of Mask R-CNN with a ResNet50 backbone. 

## **III. EXPERIMENTAL** 

## _A. EXPERIMENT PROCESS_ 

## _D. NETWORK SIZE ADJUSTMENT_ 

The optimized anchor boxes of both networks were subsequently applied to investigate the impact of network size adjustment. Both networks were adjusted their size in different ways as follows. 

The experiments were designed to investigate the impact of anchor hyperparameters and network sizes on the detection performance of rose apple skin and defects. These processes were conducted using NVIDIA Tesla T4 GPU with 16 GB memory, available on Google Colab platform. In the training phase, pre-trained weights from the COCO dataset were applied as the initial weights for both YOLOv5 and Mask R-CNN. All images in the dataset were resized to 640 × 640 and processed with configured anchors and other hyperparameters for training the networks. During training, the validation dataset was monitored for loss values. If the validation loss didn’t decrease from the lowest loss value within 10 epochs (out of 30 epochs), the training process was stopped. 

138794 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**FIGURE 4.** YOLOv5 segmentation process. 

**FIGURE 5.** Mask R-CNN process. 

**TABLE 7.** YOLOv5 with modified anchor boxes and anchor scale threshold results. 

## _B. EVALUATION METRICS_ 

The model segmentation results were compared with ground-truth labels for evaluating performance. Initially, 

Intersection over Union (IoU) metric as shown in (1) was utilized to measure an overlapping of segmented area between the prediction and ground-truth. In the evaluation, IoU 

138795 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**TABLE 8.** Mask R-CNN with modified anchor width results. 

**TABLE 9.** Performance comparison of anchor selection approaches. 

**FIGURE 7.** Rose apple’s objects width distribution. 

**FIGURE 6.** Size distribution of rose apple skin and associated defects. 

**TABLE 10.** Comparison of YOLOv5 and mask R-CNN network size and inference time. 

- FP indicated that the models generated a detection which didn’t exist in the ground-truth. 

- FN indicated that the models failed to locate an object. 

The TP, FP, and FN outcomes were calculated to evaluate the model’s efficiency with precision, recall, and F1-score metrics as shown in (2), (3), and (4), respectively. 

threshold at 0.5 was set to consider the overlapped area and determine that was true positive (TP), false positive (FP), or false negative (FN). 

- TP indicated that the models correctly predicted an object location with equal or more than the IoU threshold. 

**==> picture [165 x 24] intentionally omitted <==**

where P is prediction and G is ground-truth. 

**==> picture [195 x 23] intentionally omitted <==**

138796 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**FIGURE 8.** Rose apple’s objects height distribution. 

**FIGURE 11.** Comparing the performance of YOLOv5 and mask R-CNN on F1-score metric. 

## **IV. RESULTS AND DISCUSSION** 

## _A. RESULTS OF ANCHORS OPTIMIZATION_ 

As detailed in Table 7 and Table 8, modifying anchor size and hyperparameters significantly impacted the detection of rose apple skin and their defects. If the anchor boxes were not defined at a suitable size, detection performance significantly decreased. 

**FIGURE 9.** F1-score results of adjusting YOLOv5 depth and width multiplier. 

**FIGURE 10.** Comparison of F1-Score performed by ResNet50 and ResNet101 backbones for rose apple skin and defects detection. 

**==> picture [202 x 49] intentionally omitted <==**

In YOLOv5, adjusting the anchor size and scale threshold enhanced detection capabilities. However, adjusting only the anchor boxes while keeping the anchor scale threshold the same also significantly improved object detection. As shown in Table 7, skin detection precision increased from 0.8957 to 0.9375, while acceptable defects detection precision and recall increased from 0.4074 to 0.5229 and 0.4174 to 0.5130, respectively. Additionally, adjusting the anchor scale threshold while keeping the same anchor boxes significantly enhanced detection performance as well. The precision of detecting damaging defects increased from 0.7407 to 0.7967, and the precision and recall of detecting acceptable defects improved from 0.4569 to 0.5053 and 0.4435 to 0.5391, respectively. From the experiment results, the optimal anchor boxes were 10 × 13, 16 × 30, 33 × 23, 30 × 61, 62 × 45, 59 × 119, 116 × 90, 156 × 198, and 300 × 300 with an anchor scale threshold of 5, achieving the best F1-score for detecting rose apple skin and defects. Additionally, these anchors improved detection compared to the default YOLOv5 anchor boxes and scale threshold, with improvements of 0.39% and 1.57% for rose apple skin and defect detection, respectively. 

In Mask R-CNN, modifying only the anchor widths while maintaining the height aspect ratios significantly enhanced detection performance. As shown in Table 8, the F1-score for detecting rose apple skin and defects improved from 0.9636 to 1.0 and from 0.30 to 0.5101, respectively. The anchor widths that achieved the best F1-scores were 4, 16, 32, 64, and 300. These anchor widths improved the detection performance of rose apple skin and defects by 0.45% and 11.38%, respectively, compared to the default anchor widths. 

Comparing the detection performance between anchors obtained from the training data distribution and the K-means 

138797 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

**FIGURE 12.** Comparing the performance of YOLOv5 and mask R-CNN on precision and recall metrics. 

**FIGURE 13.** Visualization of YOLOv5 and mask R-CNN segmentation results. 

approach, as shown in Table 9, demonstrates that anchors defined from the ground-truth distribution exhibited superior detection performance compared to the K-means approach in both YOLOv5 and Mask R-CNN. 

## _B. RESULTS OF NETWORK ADJUSTMENTS_ 

Fig. 9 presents the performance evaluation of all YOLOv5 architectures utilizing the optimal anchor box configurations identified earlier. The evaluation demonstrated that YOLOv5l achieved the highest F1-score for detecting defects. The results highlight the trade-off between model complexity and performance. The smaller models, including YOLOv5n, 

YOLOv5s, and YOLOv5m, exhibited lower performance due to their reduced size. Interestingly, the larger YOLOv5x model also yielded a lower F1-score compared to YOLOv5l. However, the detection performance for rose apple skin didn’t vary significantly with the network size. Similarly, in Mask R-CNN, the evaluation of ResNet50 and ResNet101 backbones revealed a statistically non-significant difference in the metric results as demonstrated in Fig. 10. Both networks achieved impressive results for skin localization. Nevertheless, ResNet101 exhibited superior performance in detecting damaging defects. While ResNet50 yielded more precise detection of acceptable defects. However, ResNet50 backbone achieved slightly better performance in detecting 

138798 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

defects compared to ResNet101 backbone. The difference in performance was minimal, at only 0.12%. 

## _C. OVERALL PERFORMANCE COMPARISON BETWEEN YOLOv5 AND MASK R-CNN_ 

Fig. 11 demonstrates that YOLOv5 outperformed Mask R-CNN, significantly improving F1-score of defects detection 23.98%. However, YOLOv5 yielded lower performance in skin detection, with a decrease of 5.41% compared to Mask R-CNN. 

Consider the precision and recall values for each defect class, as visualized in Fig. 12, YOLOv5 exhibited minimal variation between these two metrics, suggesting a balanced performance. Conversely, Mask R-CNN demonstrated a significantly higher recall compared to precision which can infer that the network generated many false positive defects. 

Fig. 13 displays the segmentation results between YOLOv5 and Mask R-CNN, where green polygons represent ground-truth labels and yellow polygons represent predictions. The segmentation results demonstrate a high sensitivity of Mask R-CNN to objects with visual characteristics similar to defects, such as brightness, shadow, and skin texture. This can be attributed to the shiny and thin surface of rose apples, which can lead to false positive detections in the captured images. While YOLOv5 results demonstrate robustness in detecting these false positive objects. Furthermore, the higher recall values of YOLOv5, as shown in Fig. 12, suggest that the network achieved a greater number of accurate defect detections compared to Mask R-CNN. 

From this comparison, YOLOv5 significantly exhibited higher performance for detecting the acceptable and damaging defects than Mask R-CNN. While Mask R-CNN achieved a superior performance for rose apple skin detection. However, YOLOv5 offered an overall better outcome for detecting in pixel-level with network size and inference time 1.89 and 1.49 times lower than Mask R-CNN, respectively, as shown in Table 10. 

## **V. CONCLUSION** 

The anchor boxes and threshold hyperparameter adjustment significantly impacted the detection of rose apple skin and defects. Inappropriate adjusted anchor boxes size can lead to a substantial decrease in detection performance. While the networks size didn’t exhibit a significant effect on the detection performance. 

Anchoring boxes derived from the distribution of the training data outperformed those generated using K-means clustering, resulting in superior detection performance in both YOLOv5 and Mask R-CNN. 

Comparing YOLOv5 and Mask R-CNN efficiency, YOLOv5 achieved significantly superior defects detection with 23.98% improvement in F1-score, while exhibited lower performance in detecting rose apple skin only 5.41%, compared to Mask R-CNN. In addition, YOLOv5 yielded a greater robustness in distinguishing true defects from false positives arising from visual characteristics like brightness, shadow, and skin texture. YOLOv5 exhibited minimal variation between precision and recall metrics, suggesting a well-balanced performance. Conversely, Mask R-CNN 

yielded a high recall but suffered from low precision, likely according to a higher number of false positive detections. 

The overall results are the strong evidence that YOLOv5 yielded the overall better performance for detecting and segmenting the multi-scale rose apple objects than Mask R- CNN. Notably, YOLOv5 accomplished this with a network size and inference time 1.89 and 1.49 times lower than Mask R-CNN, respectively, making it more suitable for deployment on devices with limited computational resources. 

Future work will focus on improving the detection efficiency for acceptable defects. We will explore the application of alternative YOLO architectures and investigate anchor boxes adjustment to enhance pixel-level defects detection performance. 

## **REFERENCES** 

- [1] S. Charoenpoom and K. Chanda, ‘‘Enhancement of agricultural export quality standard (the case study of tubtimjun Rose apple export in Ratchaburi Province, Thailand),’’ _EUrASEANs, J. Global Socio-Economic Dyn._ , vol. 3, no. 16, pp. 46–53, Jun. 2019, doi: 10.35678/2539-5645.3. 

- [2] National Bureau of Agricultural Commodity and Food Standards Ministry of Agriculture and Cooperatives. _Thai Agriculture Standard (Java Apple)_ . Accessed: Dec. 23, 2023. [Online]. Available: https://www.acfs.go.th/standard/download/eng/javaapple.pdf 

- [3] P. I. Ritharson, K. Raimond, X. A. Mary, and J. E. Robert, ‘‘DeepRice: A deep learning and deep feature based classification of Rice leaf disease subtypes,’’ _Artif. Intell. Agricult._ , vol. 11, pp. 34–49, Mar. 2024, doi: 10.1016/j.aiia.2023.11.001. 

- [4] A. Chaturvedi, S. Sharma, and R. R. Janghel, ‘‘Detection of external defects in tomatoes using deep learning,’’ _J. Ambient Intell. Humanized Comput._ , vol. 14, no. 3, pp. 2709–2721, Jan. 2023, doi: 10.1007/s12652023-04514-y. 

- [5] S. G. Paul, A. A. Biswas, A. Saha, M. S. Zulfiker, N. A. Ritu, I. Zahan, M. Rahman, and M. A. Islam, ‘‘A real-time applicationbased convolutional neural network approach for tomato leaf disease classification,’’ _Array_ , vol. 19, Sep. 2023, Art. no. 100313, doi: 10.1016/j.array.2023.100313. 

- [6] N. Upadhyay and N. Gupta, ‘‘Diagnosis of fungi affected apple crop disease using improved ResNeXt deep learning model,’’ _Multimedia Tools Appl._ , vol. 83, no. 24, pp. 64879–64898, Jan. 2024, doi: 10.1007/s11042023-18094-8. 

- [7] J. Jayanth, M. Mahadevaswamy, and M. Shivakumar, ‘‘Fruit quality identification and classification by convolutional neural network,’’ _Social Netw. Comput. Sci._ , vol. 4, no. 3, p. 220, Feb. 2023, doi: 10.1007/s42979-02201527-w. 

- [8] K. Goyal, P. Kumar, and K. Verma, ‘‘AI-based fruit identification and quality detection system,’’ _Multimedia Tools Appl._ , vol. 82, no. 16, pp. 24573–24604, Nov. 2022, doi: 10.1007/s11042-022-14188-x. 

- [9] A. H. N. Hidayah, S. Ahmad Radzi, N. A. Razak, W. H. M. Saad, Y. C. Wong, and A. A. Naja, ‘‘Disease detection of solanaceous crops using deep learning for robot vision,’’ _J. Robot. Control (JRC)_ , vol. 3, no. 6, pp. 790–799, Dec. 2022, doi: 10.18196/jrc.v3i6.15948. 

- [10] J. Yao, J. Qi, J. Zhang, H. Shao, J. Yang, and X. Li, ‘‘A real-time detection algorithm for kiwifruit defects based on YOLOv5,’’ _Electronics_ , vol. 10, no. 14, p. 1711, Jul. 2021, doi: 10.3390/electronics10141711. 

- [11] M. Karthikeyan, T. S. Subashini, R. Srinivasan, C. Santhanakrishnan, and A. Ahilan, ‘‘YOLOAPPLE: Augment YOLOv3 deep learning algorithm for apple fruit quality detection,’’ _Signal, Image Video Process._ , vol. 18, no. 1, pp. 119–128, Aug. 2023, doi: 10.1007/s11760-023-02710-z. 

- [12] J. L. de Moraes, J. de Oliveira Neto, C. Badue, T. Oliveira-Santos, and A. F. de Souza, ‘‘YOLO-papaya: A papaya fruit disease detector and classifier using CNNs and convolutional block attention modules,’’ _Electronics_ , vol. 12, no. 10, p. 2202, May 2023, doi: 10.3390/electronics12102202. 

- [13] Z. Zhao, Y. Hicks, X. Sun, and C. Luo, ‘‘Peach ripeness classification based on a new one-stage instance segmentation model,’’ _Comput. Electron. Agricult._ , vol. 214, Nov. 2023, Art. no. 108369, doi: 10.1016/j.compag.2023.108369. 

138799 

VOLUME 12, 2024 

W. Paewboontra, N. Nimsuk: Detecting Multi-Scale Rose Apple Skin and Defects Using Instance Segmentation 

- [14] X. Liang, X. Jia, W. Huang, X. He, L. Li, S. Fan, J. Li, C. Zhao, and C. Zhang, ‘‘Real-time grading of defect apples using semantic segmentation combination with a pruned YOLO V4 network,’’ _Foods_ , vol. 11, no. 19, p. 3150, Oct. 2022, doi: 10.3390/foods11193150. 

- [15] M. Macías-Macías, H. Sánchez-Santamaria, C. J. García Orellana, H. M. González-Velasco, R. Gallardo-Caballero, and A. García-Manso, ‘‘Mask R-CNN for quality control of table olives,’’ _Multimedia Tools Appl._ , vol. 82, no. 14, pp. 21657–21671, Feb. 2023, doi: 10.1007/s11042-02314668-8. 

- [16] S. Uˇguz, G. Sikaroˇglu, and A. Yaˇgiz, ‘‘Disease detection and physical disorders classification for citrus fruit images using convolutional neural network,’’ _J. Food Meas. Characterization_ , vol. 17, no. 3, pp. 2353–2362, Dec. 2022, doi: 10.1007/s11694-022-01795-3. 

- [17] U. Afzaal, B. Bhattarai, Y. R. Pandeya, and J. Lee, ‘‘An instance segmentation model for strawberry diseases based on mask R- CNN,’’ _Sensors_ , vol. 21, no. 19, p. 6565, Sep. 2021, doi: 10.3390/ s21196565. 

- [18] H. Wang, Q. Mou, Y. Yue, and H. Zhao, ‘‘Research on detection technology of various fruit disease spots based on mask R- CNN,’’ in _Proc. IEEE Int. Conf. Mechatronics Autom. (ICMA)_ , Beijing, China, Oct. 2020, pp. 1083–1087, doi: 10.1109/ICMA49215.2020. 9233575. 

- [19] X. Cai, Y. Zhu, S. Liu, Z. Yu, and Y. Xu, ‘‘FastSegFormer: A knowledge distillation-based method for real-time semantic segmentation of surface defects in navel oranges,’’ _Comput. Electron. Agricult._ , vol. 217, Feb. 2024, Art. no. 108604, doi: 10.1016/j.compag.2023.108604. 

- [20] R. Siddiqi, ‘‘Automated apple defect detection using state-of-the-art object detection techniques,’’ _Social Netw. Appl. Sci._ , vol. 1, no. 11, p. 1345, Oct. 2019, doi: 10.1007/s42452-019-1393-4. 

- [21] J. Feng, Z. Wang, S. Wang, S. Tian, and H. Xu, ‘‘MSDD-YOLOX: An enhanced YOLOX for real-time surface defect detection of oranges by type,’’ _Eur. J. Agronomy_ , vol. 149, Sep. 2023, Art. no. 126918, doi: 10.1016/j.eja.2023.126918. 

- [22] J. Wang, W. Wang, Z. Zhang, X. Lin, J. Zhao, M. Chen, and L. Luo, ‘‘YOLO-DD: Improved YOLOv5 for defect detection,’’ _Comput., Mater. Continua_ , vol. 78, no. 1, pp. 759–780, Jan. 2024, doi: 10.32604/cmc.2023.041600. 

- [23] Z. Ameli, S. J. Nesheli, and E. N. Landis, ‘‘Deep learning-based steel bridge corrosion segmentation and condition rating using mask RCNN and YOLOv8,’’ _Infrastructures_ , vol. 9, no. 1, p. 3, Dec. 2023, doi: 10.3390/infrastructures9010003. 

   - [32] C.-Y. Wang, H.-Y. Mark Liao, Y.-H. Wu, P.-Y. Chen, J.-W. Hsieh, and I.-H. Yeh, ‘‘CSPNet: A new backbone that can enhance learning capability of CNN,’’ in _Proc. IEEE/CVF Conf. Comput. Vis. Pattern Recognit. Workshops (CVPRW)_ , Seattle, WA, USA, Jun. 2020, pp. 1571–1580, doi: 10.1109/CVPRW50498.2020.00203. 

   - [33] G. Jocher and S. Waxmann. _Ultralytics YOLOv5 Architecture_ . Ultralytics. Accessed: Mar. 10, 2024. [Online]. Available: https://docs. ultralytics.com/yolov5/tutorials/architecture_description/ 

   - [34] D. Bolya, C. Zhou, F. Xiao, and Y. J. Lee, ‘‘YOLACT: Real-time instance segmentation,’’ in _Proc. IEEE/CVF Int. Conf. Comput. Vis. (ICCV)_ , Oct. 2019, pp. 9156–9165, doi: 10.1109/ICCV.2019.00925. 

   - [35] K. He, G. Gkioxari, P. Dollár, and R. Girshick, ‘‘Mask R-CNN,’’ in _Proc. IEEE Int. Conf. Comput. Vis. (ICCV)_ , Venice, Italy, Oct. 2017, pp. 2980–2988, doi: 10.1109/ICCV.2017.322. 

   - [36] T.-Y. Lin, P. Dollár, R. Girshick, K. He, B. Hariharan, and S. Belongie, ‘‘Feature pyramid networks for object detection,’’ in _Proc. IEEE Conf. Comput. Vis. Pattern Recognit. (CVPR)_ , Honolulu, HI, USA, Jul. 2017, pp. 936–944, doi: 10.1109/CVPR.2017.106. 

   - [37] K. A. Hashmi, D. Stricker, M. Liwicki, M. N. Afzal, and M. Z. Afzal, ‘‘Guided table structure recognition through anchor optimization,’’ _IEEE Access_ , vol. 9, pp. 113521–113534, 2021, doi: 10.1109/ACCESS.2021.3103413. 

   - [38] X. Xu, X. Zhang, and T. Zhang, ‘‘SAR ship detection using YOLOv5 algorithm with anchor boxes cluster,’’ in _Proc. IEEE Int. Geosci. Remote Sens. Symp._ , Kuala Lumpur, Malaysia, Jul. 2022, pp. 2139–2142, doi: 10.1109/IGARSS46834.2022.9884857. 

   - [39] L. Wang, Y. Lin, W. Sun, and Y. Wu, ‘‘Improved faster-RCNN algorithm for mask wearing detection,’’ in _Proc. IEEE 4th Adv. Inf. Manage., Communicates, Electron. Autom. Control Conf. (IMCEC)_ , vol. 4, Chongqing, China, Jun. 2021, pp. 1119–1124, doi: 10.1109/IMCEC51613.2021.9482098. 

   - [40] Y. Wang and L. Pan, ‘‘YOLOV5s-face face detection algorithm,’’ in _Proc. China Autom. Congr. (CAC)_ , Xiamen, China, Nov. 2022, pp. 1107–1112, doi: 10.1109/CAC57257.2022.10054674. 

   - [41] W. Hou, S. Wen, P. Li, and S. Feng, ‘‘Surface defect detection of fabric based on improved faster R-CNN,’’ in _Proc. IEEE Int. Conf. Sensors, Electron. Comput. Eng. (ICSECE)_ , Jinzhou, China, Aug. 2023, pp. 600–604, doi: 10.1109/icsece58870.2023.10263522. 

   - [42] S. Zhou, S. Ao, Z. Yang, and H. Liu, ‘‘Surface defect detection of steel plate based on SKS-YOLO,’’ _IEEE Access_ , vol. 12, pp. 91499–91510, 2024, doi: 10.1109/ACCESS.2024.3422244. 

- [24] G. Revathy and R. Kalaivani, ‘‘Fabric defect detection and classification via deep learning-based improved mask RCNN,’’ _Signal, Image Video Process._ , vol. 18, no. 3, pp. 2183–2193, Dec. 2023, doi: 10.1007/s11760023-02884-6. 

- [25] A. Fatima, I. Shafi, H. Afzal, K. Mahmood, I. D. L. T. Díez, V. Lipari, J. B. Ballester, and I. Ashraf, ‘‘Deep learning-based multiclass instance segmentation for dental lesion detection,’’ _Healthcare_ , vol. 11, no. 3, p. 347, Jan. 2023, doi: 10.3390/healthcare11030347. 

- [26] H. Soltani, M. Amroune, I. Bendib, M.-Y. Haouam, E. Benkhelifa, and M. M. Fraz, ‘‘Breast lesions segmentation and classification in a two-stage process based on mask-RCNN and transfer learning,’’ _Multimedia Tools Appl._ , vol. 83, no. 12, pp. 35763–35780, Sep. 2023, doi: 10.1007/s11042023-16895-5. 

WILASINEE PAEWBOONTRA was born in Bangkok, in 1996. She received the bachelor’s degree in electrical engineering from the Department of Electrical and Computer Engineering, Thammasat University, in 2019, where she is currently pursuing the master’s degree in electrical and computer engineering. 

- [27] Y. Zhang, H. Zhang, Q. Huang, Y. Han, and M. Zhao, ‘‘DsP-YOLO: An anchor-free network with DsPAN for small object detection of multiscale defects,’’ _Exp. Syst. Appl._ , vol. 241, May 2024, Art. no. 122669, doi: 10.1016/j.eswa.2023.122669. 

- [28] P. Jiang, Y. Li, Y. Liu, and N. Lu, ‘‘Lymphocyte detection method based on improved YOLOv5,’’ _IEEE Access_ , vol. 12, pp. 772–781, 2024, doi: 10.1109/ACCESS.2023.3347451. 

- [29] Z. Situ, S. Teng, W. Feng, Q. Zhong, G. Chen, J. Su, and Q. Zhou, ‘‘A transfer learning-based YOLO network for sewer defect detection in comparison to classic object detection methods,’’ _Develop. Built Environ._ , vol. 15, Oct. 2023, Art. no. 100191, doi: 10.1016/j.dibe.2023. 100191. 

- [30] Y. Mao, J. Yuan, Y. Zhu, and Y. Jiang, ‘‘Surface defect detection of smartphone glass based on deep learning,’’ _Int. J. Adv. Manuf. Technol._ , vol. 127, nos. 11–12, pp. 5817–5829, Jul. 2023, doi: 10.1007/s00170-02311443-9. 

- [31] W. Meng and Y. Yuan, ‘‘SGN-YOLO: Detecting wood defects with improved YOLOv5 based on semi-global network,’’ _Sensors_ , vol. 23, no. 21, p. 8705, Oct. 2023, doi: 10.3390/s23218705. 

NITIKARN NIMSUK was born in Udon Thani, Thailand, in 1980. He received the bachelor’s degree in electrical and electronics engineering and the master’s and Ph.D. degrees in physical electronics from Tokyo Institute of Technology, Tokyo, Japan, in 2005 and 2008, respectively. Currently, he is a Lecturer and a Researcher with the Department of Electrical and Computer Engineering, Thammasat University, Thailand. 

138800 

VOLUME 12, 2024 

