Wiley Journal of Food Processing and Preservation Volume 2024, Article ID 5818803, 10 pages https://doi.org/10.1155/2024/5818803 

## Research Article 

## A New Method to Optimize Deep CNN Model for Classification of Regular Cucumber Based on Global Average Pooling 

## Sajad Haseli Golzar , Hossein Bagherpour , and Jafar Amiri Parian 

Department of Biosystems Engineering, Faculty of Agriculture, Bu-Ali Sina University, Hamedan, Iran 

Correspondence should be addressed to Hossein Bagherpour; h.bagherpour@basu.ac.ir 

Received 20 May 2024; Accepted 6 August 2024 

Academic Editor: Ravi Pandiselvam 

Copyright © 2024 Sajad Haseli Golzar et al. This is an open access article distributed under the Creative Commons Attribution License, which permits unrestricted use, distribution, and reproduction in any medium, provided the original work is properly cited. 

Traditional methods of separating defective cucumbers are inherently labor-intensive and time-consuming. However, with the emergence of intelligent farming practices, deep learning (DL) algorithms, particularly in the fields of image processing and machine vision, have demonstrated significant potential to address this challenge. The main objective of this research study is to develop a DL-based algorithm capable of classifying cucumbers into three distinct categorical groups based on their visual characteristics: defective, curved, and sound (straight green). For this purpose, in addition to inspect the more accurate InceptionResNetV2 as a transfer learning method, the modified convolutional neural network (CNN) (MCNN) incorporating global average pooling (GAP) was proposed to streamline the architecture and minimize trainable parameters. The results demonstrate that the accuracy of CNN with the GAP layer outperforms the fully connected (FC) layer (FCL). The accuracies for the proposed CNN with GAP, proposed CNN with FCL, and InceptionResNetV2 were 94.14%, 92.92%, and 91.21%, respectively, highlighting the efficiency of the CNN with GAP in cucumber classification and its potential to replace conventional grading methods. The overall results indicated that the implementation of dropout did not yield any improvements for the developed models. Rather, the best performance of the CNNs was achieved when utilizing 64 neurons in the hidden layer. 

**Keywords:** cucumber; global average pooling; machine vision; sorting 

## 1. Introduction 

According to the FAO reports, the global cultivated area and the production quantities of cucumbers and gherkins were approximately 2.17 million hectares and 93.5 million t in 2021 [1]. The production of cucumber is huge, and it is one of the most popular and competitive agricultural products; hence, its processing is of great importance in the industry. At present, most industries that process cucumber mainly use manual grading, which is time-consuming, labor-intensive, and less reliable. Also, in the mechanical sorting, cucumbers are classified by passing them through gaps in metal bars and can cause mechanical damage. 

Image processing techniques have a high potential to improve the efficiency of the cucumber sorting and minimize its damage. Based on image processing, several features such as texture, outline, and color can be extracted from the 

cucumber surface [2, 3]. In addition, the internal quality can be identified using an image. For example, hyperspectral imaging was employed to diagnose cucumbers based on internal defect and achieved an accuracy of 88.6% [4] and 91.1% [5]. In the traditional imaging process, several steps must be conducted to produce the expected output. In this procedure, each image is segmented manually and then identified using a special classifier [6]. The challenge with this traditional method is that it needs to choose special features that have a high correlation with assigned classes or labels. Also, as the number of classes increases, feature extraction becomes more difficult [7]. 

A convolutional neural network (CNN) is a type of deep learning (DL) algorithm that is designed to automatically and adaptively extract features from input images and has significantly improved the ability of image classification and object detection [8]. Because of the great potential of 

Journal of Food Processing and Preservation 

2 

these networks, CNN has gotten more attention from researchers in various agriculture automation applications in recent years, where image classification and object detection are necessary [9, 10]. 

In the related note, Thuyet, Kobayashi, and Matsuo [11] introduce a sorting system equipped with the DL algorithm to classify the cloves of garlic into three distinct categories of good, bad, and scratched. The predicted precision metrics for the individual classes were as follows: 95% for the good class, 68% for the bad class, and 100% for the scratched class. In the study to classify a carrot into four classes of bent, normal, fibrous root, and black-spotted, the accuracy of 98% was achieved when using the ResNet101 as the backbone architecture and support vector machine (SVM) as the classifier [6]. Su et al. [12] set up a visual machine system composed of a CNN model and a softmax regression model to grade potatoes into six different classes based on size and tube appearance. They obtained 94.4% accuracy for size detection but a low success rate in appearance classification. Jahanbakhshi and Kheiralipour [13] used SVM and artificial neural network (ANN) to classify carrot samples and reported the total accuracies of 89.62% and 98.5%, respectively. 

In the latest research conducted in the field of cucumber sorting, Gan et al. [14] introduce a grading system that automatically sorts cucumbers based on geometry and appearance properties. They reported that sorting based on defects and size was performed with 92 and 98% accuracy rates, respectively. The low prediction accuracy of 92% for the defective class was the main drawback of this paper for use in industry. Furthermore, in this study, only the detection of defective samples was examined, and there was no discussion about the detection of curve samples. On the other hand, Kheiralipour and Pormah [15] graded just curved cucumber using the image processing technique and ANN method. They reported a classification accuracy of 97.1%. 

The presence of curved and defective specimens is frequently found in many regular cucumber varieties, and their detection is necessary in the grading process. Generally, increasing the number of classes can impose more difficulties on many classification methods [16]. Therefore, simultaneously examining multiple classes is necessary and essential in the classification process. Additionally, in the previously conducted researches, only transfer learning methods were used, and a dedicated deep neural network model for the detection of multiple classes was not developed. 

The implementation of the global average pooling (GAP) layer can regularize the structure of the entire neural network architecture. Each output channel of the GAP layer corresponds to the representative features of a particular category, making the relationship between output and feature category more intuitive. Consequently, the employment of the GAP layer instead of the traditional fully connected (FC) layer (FCL) serves to enhance the overall performance of the network and increase the accuracy of the recognition tasks. 

By reviewing the research history, since the classification of green straight, curved, and defective (or spotted) cucum- 

bers has not been conducted simultaneously based on the DL technology and machine learning, the overall objective of this study is to develop a system that automatically detects three classes of cucumber based on improved proposed CNN-GAP model. In addition, to investigate the ability of the proposed model, the performance of the accurate and important transfer learning model of InceptionResNetV2 was investigated too. 

## 2. Materials and Methods 

The research material consisted of 80 kg of regular cucumbers collected from a field in Hamedan, Bahar, Iran. After harvesting, all samples were cleaned, washed, and separated into three classes including straight (sound), curved, and defective. All images were acquired under controlled conditions in the box with dimensions of 45 mm × 45 mm × 40 mm (length × width × height). For tacking images, each cucumber sample was put on a blue background paper under a same illumination system including four linear LEDs (270 lm/ft) positioned on the inner surface of the adjustable box lid. Additionally, a smartphone device (Samsung Galaxy A6+, South Korea) with a display resolution of 1080 × 2220 pixels was placed at the center of the box lid (Figure 1). In Figure 2 some samples of captured images for three classes were illustrated. 

2.1. Image Processing. In this research, 820 cucumbers including 350 images of sound, 247 images of curved, and 223 images of defective samples were captured. Since DL models need to be trained on a sufficient number of images to be able to learn the task, we applied mirroring, rotating, and color manipulation processes for data augmentation [17]. In color manipulations, contrast of images was changed by about −0.2 (Figure 3). 

After data augmentation, the dataset contained 820 images, reaching to 3280 images. From the total number of data, 70%, 20%, and 10% images were randomly selected for training, validation, and testing of the network, respectively. 

2.2. Dropout. In the deep neural networks, due to a large number of parameters, overfitting is a major problem in model learning. Overfitting occurs when a CNN model shows high accuracy on the training but is not able to generalize well to test data. The dropout layer is a regularization technique used in CNN for addressing this problem. This regularization technique randomly deactivates neurons and their corresponding connections within the neural network architecture during the training process. This approach helps prevent excessive coadaptation among the network units, thereby improving the model’s generalization capabilities [18, 19]. In this study, different values of dropout factor (0.1, 0.3, and 0.5) between flatten and hidden layers were used. 

2.3. Architecture of the Proposed CNN Model. The configurations for the proposed CNN architecture, including the number of convolution layers, number of pooling layers, number of filters, flatten layer, and dense layers, were illustrated in Figure 4. In each layer of convolutional blocks, 

Journal of Food Processing and Preservation 

3 

**==> picture [130 x 124] intentionally omitted <==**

**----- Start of picture text -----**<br>
(a) (b)<br>[<br>(c) (d)<br>**----- End of picture text -----**<br>


Figure 1: Different views of the imaging box: (a) external view, (b) position of camera, (c) internal view, and (d) box lid and linear LED. 

three processes of convolution, pooling, and batch normalization were done. The convolution layers with a kernel size of 3 × 3 were used to extract the important features, including color, shape, and texture. After the convolutional layer, max-pooling layer of 2 × 2 with a strid of two was used to reduce the size or dimensions of the feature maps, and then, several batch normalization layers were used between each layer to speed up and to facilitate the training. The incorporation of the batch normalization technique enables the use of substantially higher learning rates, which consequently accelerates the training process of the CNN. Furthermore, this technique makes weights easier to initialize [20]. 

The architecture of the classifier contains four layers including GAP (or FCL), dropout, dense, and softmax (with Rectification Linear Unit [ReLU]). In the convolutional and dense layer, the ReLU was used as an activation function. 

In this study, we investigate and compare two methods of GAP layer and FCL as an input layer of classifier block (Figure 4). Using the GAP method in the classifier block prevents the overfitting problem by decreasing complexity and the number of parameters [10, 21]. Compared with a FCL, in the GAP method, the average of each feature maps of the pooling layer is considered as input to the classifier layer, which reduces the spatial dimensions of the input matrix and consequently reduces the number of parameters. In the GAP method, the spatial dimension of a tensor reduces from _N_ × _M_ × _D_ to a tensor with the dimension of 1 × 1 × _D_ . 

Also, to compare and check the ability of the proposed models, the performance of the pretrained InceptionResNetV2 network was investigated too. Based on the previous studies that examined the transfer learning techniques, the InceptionResNetV2 model gained better scores in the classification tasks [22, 23]. 

To train the proposed or modified CNN (MCNN) model and pretrained InceptionResNetV2 model, we used the Colab (Google Colaboratory) platform which is TensorFlow backend and Keras library. Prior to training, all cucumber images were stored on private Google Drive to be called for while executing the models. Networks were trained with the Adam optimizer, and the ReLU function was employed in the convolutional layer. In the output layer, the softmax activation function was utilized to classify the images with probabilistic values between zero and one. For the proposed CNN models, the specific hyperparameter configurations were as follows: a batch size of 32, a total of 50 training epochs, an initial learning rate of 0.001 with a decay rate of 0.9 applied every 10 epochs, and a momentum value of 0.9. 

2.4. Evaluation of Model’s Performance. There are several metrics used to evaluate the prediction result of the developed DL model. To enable a comparative analysis of the models, the performance of the CNN architectures was evaluated using various statistical metrics, including accuracy, precision, recall, and F1-score, which are formally defined in the subsequent Equations (1)–(4) [24, 25]. In these mathematical equations, the parameter TP denotes the number of true positive instances that were accurately classified as positive. TN represents the number of true negative samples that were correctly identified as negative. Additionally, FP signifies the count of true negative samples that were erroneously predicted as positive, and FN indicates the number of true positive samples that were incorrectly classified as negative. 

**==> picture [193 x 129] intentionally omitted <==**

## 3. Results and Discussions 

The confusion matrix of the cucumber classification through CNN is presented in Figure 5. According to these confusion matrices, InceptionResNetV2 and proposed model (FCL) that both used FCL in the classification block illustrated low accuracy in the prediction of defective samples, whereas the accuracy of these models in the prediction of sound and curved samples is relatively high. The confusion matrix of the proposed model (GAP) shows the high potential of this method in the classification of all classes. In the GAP method, just three defective (3.3%) cucumbers were classified incorrectly as curved or sound samples, whereas in the proposed model (FCL) and InceptionResNetV2, 12 (13.3%) and 14 (15.7%) defective samples were incorrectly classified, respectively. 

Journal of Food Processing and Preservation 

4 

**==> picture [238 x 8] intentionally omitted <==**

**----- Start of picture text -----**<br>
(a) (b) (c)<br>**----- End of picture text -----**<br>


Figure 2: Three classes of cucumbers including (a) defective, (b) curved, and (c) sound. 

**==> picture [282 x 115] intentionally omitted <==**

**----- Start of picture text -----**<br>
Original image<br>Flip horizontal 45 Deg+zoom in Contrast (–0.2)<br>**----- End of picture text -----**<br>


Figure 3: Data augmentation using mirroring, rotating-zooming, and contrast. 

To evaluate the accuracy and losses of MCNN models, the validation dataset curves were compared as shown in Figure 6. The trend of accuracy and loss curves demonstrates a good fitting for classifiers. The excellent fitting of the curves indicated that the number and portion of the data used for the training and validation processes were sufficient. Additionally, the downward trajectory exhibited by the loss diagrams illustrates the proposed model’s proficient performance in classifying the images of cucumbers. As illustrated in Figure 6, the proposed GAP model depicts a significant improvement in terms of classification accuracy compared with proposed FCL and pretrained InceptionResNetV2 models. This remarkable improvement demonstrates that 

the proposed CNN with GAP presents superior advantages in feature learning and generalization. 

In examining the effect of dropout on network performance. We found that dropout in the FCLs is not effective for regularization. The dropout rate of 0.5 has decreased the accuracy of the models, but at the dropout rate of 0.3, the accuracy of the InceptionResNetV2 model increased to some extent. Table 1 shows the effect of using the dropout rate of 0.3 on the accuracy of the models. According to these results, the accuracy of InceptionResNetV2 has increased by 0.86%, but in proposed models which used FCL and GAP, it has decreased by 0.36% and 0.79%, respectively. These results indicated that the dropout factor has very little effect 

Journal of Food Processing and Preservation 

5 

**==> picture [428 x 334] intentionally omitted <==**

**----- Start of picture text -----**<br>
ee Layer 1 es Layer 2  es Layer 3 La I yer 4 FC layer<br>224×224×3<br>448 - 46 4640 - 128 18496 - 256 73856 - 512 8256 - 195<br>r | [| | | ft | ff f[ | Jf f| [®}, fF [|]<br>Number of parameters<br>a<br>iy can<br>GAP<br>Feature maps<br>Fully connected<br>Feature maps Fully connected<br>Flatten layer<br>Fully connected layer Global average pooling layer<br>(64) (3)<br>Dense 1 Dropout Dense 2<br>Convolution 1 (224×224, 16) Max-pooling (112×112, 16) Convolution 2  (112×112, 32) Max-pooling (56×56, 32) Convolution 3  (56×56, 64) Max-pooling (28×28, 64) Convolution 4 (28×28, 128) Max-pooling (14×14, 128)<br>Batch normalization Batch normalization Batch normalization Batch normalization Flatten (FCL-GAP)<br>**----- End of picture text -----**<br>


Figure 4: Architecture of the proposed model, consisting of four convolutional layers and one classifier layer. The impact of using two flattening methods, global average pooling, and fully connected layer on the model's performance was investigated. 

on the accuracy of the models, and hence, there is no point of using the more complicated models. Our results were opposite the results of Nasiri, Taheri-Garavand, and Zhang [26] and Albarrak et al.’s [27] studies on the classification of date fruit using CNN, which showed an increase in accuracy by 3% and 2% at the dropout rate of 0.5, respectively. However, the results of the current study are similar to the results [28, 29] that used the dropout factor to optimize CNN models in the object localization and semantic segmentation. The low performance of the proposed models with dropout can be related to the capacity of the network. When the network is small and shallow relative to the dataset, regularization is usually unnecessary [30, 31]. 

To study the effect of the number of neurons in the hidden layer on the model’s performance, four different numbers of neurons (ranging from 64 to 256) in the hidden layers were investigated. The results showed that the performance of the models decreased slightly with the increase in the number of neurons in all investigated models. It can be observed that by increasing the number of neurons from 64 to 256, the accuracy of forecasting was reduced by 2.4%, 3.4%, and 1.2% for InceptionResNetV2, proposed model (FCL), and proposed model (GAP), respectively. The overall results indicated that adding more neurons only consumes more time without a noticeable change in the efficiency. 

The reason of decreasing accuracy with increasing the number of neurons is probably due to the fact that more trainable parameters are added to the models and it became more complex. It is noted that although in some studies, the performance of the neural network is better with more neurons [32], some studies showed that increasing neurons in the hidden layer has a negative effect on the performance. In the similar study to investigate the effect of the number of neurons (ranging from 15 to 20) to predict elastic modulus of pavement layers, the best performance of the network was achieved with 15 neurons [33]. In the other study of facial expression recognition with CNNs, the average efficiency of 86.34%, 87.99%, and 87.48% was obtained with 256, 512, and 1024 neurons, respectively. 

Table 1 shows the evaluation parameters of the proposed and pretrained methods for test dataset. This result clearly shows that proposed GAP outperforms other models. The proposed GAP model offers the best accuracy of 94.46% and an average F1-score of 94.30%, whereas the accuracies of proposed FCL and InceptionResNetV2 are 93.23% and 91.38%, respectively. Therefore, the proposed GAP improves the accuracy by 1.32% and 3.37% compared to proposed FCL and InceptionResNetV2. In the assessment of models, it is imperative that not only accuracy but also precision and recall be maintained at high levels. As Table 1 shows, 

Journal of Food Processing and Preservation 

6 

**==> picture [355 x 328] intentionally omitted <==**

**----- Start of picture text -----**<br>
Predicted Predicted<br>Curve Defect Sound Curve Defect Sound<br>120 120<br>94 4 1 98 0 1<br>100 100<br>80 80<br>2 86 1 3 77 9<br>60 60<br>40 40<br>0 10 130 20 0 9 131 20<br>on 0 0<br>Proposed model (GAP) Proposed model (FCL)<br>Predicted<br>Curve Defect Sound<br>120<br>95 4 0<br>100<br>80<br>5 75 9<br>60<br>40<br>1 9 130 20<br>| 0<br>InceptionResNetV2<br>Curve Curve<br>Actual Defect Actual Defect<br>Sound Sound<br>Curve<br>Actual Defect<br>Sound<br>**----- End of picture text -----**<br>


Figure 5: The confusion matrices obtained from three CNN models (proposed GAP, FCL, and InceptionResNetV2) for the classification of regular field cucumber. The main diagonal elements within the confusion matrix represent the number of instances that were correctly classified for each respective class. Conversely, the off-diagonal elements denote the number of incorrect detections. 

**==> picture [461 x 220] intentionally omitted <==**

**----- Start of picture text -----**<br>
1 3.5<br>0.9 3<br>0.8 2.5<br>0.7 2<br>0.6 1.5<br>0.5 1<br>0.4 0.5<br>0.3 =—— 0<br>0 10 20 30 40 50 0 10 20 30 40 50<br>Epoch Epoch<br>Custom-GAP Custom-GAP<br>Custom-FCL Custom-FCL<br>InceptionResNetV2 InceptionResNetV2<br>(a) (b)<br>Loss<br>Accuracy (%)<br>**----- End of picture text -----**<br>


Figure 6: (a) Accuracy and (b) loss curves of classifiers proposed GAP, proposed FCL, and InceptionResnetV2. 

Journal of Food Processing and Preservation 

7 

Table 1: Overall classification performance of DCNN models for test dataset. 

|**Cucumber class**<br>InceptionResNetV2<br>Curve<br>Defect<br>Straight<br>Proposed model (FCL)<br>Curve<br>Defect<br>Straight<br>Proposed model (GAP)<br>Curve<br>Defect<br>Straight|**Support**<br>99<br>89<br>137<br>99<br>89<br>137<br>99<br>89<br>137|**Precision**<br>94.06<br>85.23<br>93.38<br>97.03<br>88.51<br>93.43<br>97.92<br>86.00<br>98.45|**Recall**<br>95.96<br>84.27<br>92.70<br>98.99<br>86.52<br>93.43<br>94.95<br>96.63<br>92.70|**F1-score**<br>95.00<br>84.75<br>93.04<br>98.00<br>87.50<br>93.43<br>96.41<br>91.01<br>95.49|**Accuracy**<br>91.38<br>93.23<br>94.46|
|---|---|---|---|---|---|



Table 2: Literature review for detection and classification for agricultural products. 

|**Object**<br>Carrot<br>Cucumber<br>Cucumber<br>Garlic<br>CIFAR images<br>Rice<br>Cucumber|**Class type**<br>Abnormal, normal, fbrous roots, black-spotted, bent<br>No defect, defective<br>Normal, defective<br>Good, bad, scratched<br>10 classes of CIFAR dataset<br>4 diseases of rice<br>Sound, defective, and curve|**Number of images **<br>11,000<br>4620<br>230<br>800<br>60,000<br>5932<br>820|**Model method **<br>CNN-FCL<br>CNN-FCL<br>CNN-FCL<br>CNN-FCL<br>CNN-FCL<br>CNN-GAP<br>CNN-FCL<br>CNN-GAP<br>CNN-FCL<br>CNN-GAP|**Accuracy (%)**<br>98<br>92<br>91.1<br>88<br>90.65<br>94.20<br>89.77<br>96.50<br>93.23<br>94.46|**References**<br>[6]<br>[14]<br>[5]<br>[11]<br>[35, 38]<br>[37]<br>Present study|
|---|---|---|---|---|---|



the precision and recall of the proposed GAP model for all classes are in the acceptable range. Furthermore, in the proposed GAP model, the F1-score index, which represents the harmonic mean of precision and recall, surpasses those of other models across all classes. The mean F1-score across all classes was 94.30% for the proposed CNN-GAP model, 92.97% for the proposed CNN-FCL model, and 90.93% for the InceptionResNetV2 architecture. The reasons for the high accuracy and F1-score of the proposed GAP model compared with proposed FCL can be related to the feature selection method. The GAP method has the capability to dilute the combination of the relative positions of different feature extracted by the convolutional layers. Moreover, the model architecture can achieve a direct mapping between the output channels and the feature categories, thereby reducing the overall number of model parameters and improving efficiency. Therefore, the features trained by convolution are more effective [34]. In this study, by comparing two methods of FLC and GPA, the GPA method reduced 1,497,600 parameters. In the studies to investigate the combination of GAP with CNN for image classification [35], identification of medicinal plants [10], apple leaf disease recognition [36], and rice plant disease classification [37], similar results were reported. 

Based on our knowledge, few studies were found in the literature regarding the use of CNN to classify cucumber and similar products such as carrot (Table 2). All of these studies just investigated the capability of DL networks in the classification of these fruits, and no improvement has been done for those parameters. As the results of this table show, in the classification of CIFAR images [35, 38] and rice varieties [37], replacing the FCL with the GAP layer, superior results were obtained through the training process. Compared to related and similar studies, we found only two studies [5, 14] that used DL methods to classify cucumbers into two and three classes, respectively. Both of these studies applied a FCL in the final layer of the convolutional blocks. The results of our study showed that using the proposed CNN-GAP approach improved the accuracy by 2.67% and 3.68% as compared with studies [5, 14], respectively. 

The results of our study highlight that, unlike the conventional CNN-FCL method, the proposed CNN-GAP method can automatically extract important features from medicinal plant leaves and classify them with an accuracy of up to 99%. Hence, there is no need to extract the features manually. Furthermore, experimental results indicated that our approach outperformed previous studies for identifying 

Journal of Food Processing and Preservation 

8 

**==> picture [10 x 88] intentionally omitted <==**

**----- Start of picture text -----**<br>
(a)<br>(b)<br>**----- End of picture text -----**<br>


Figure 7: Samples of two similar products, namely, (a) curve, defect, and sound Armenian cucumber and (b) curve, defect, and sound green squash, from left to right, respectively, were employed to test the CNN-GAP model and investigate the generalization capabilities of the developed architecture. 

medicinal plants in terms of precision, sensitivity, specificity, and AUC by 99.6, 99.6, 99.8, and 99.7%, respectively. 

For further investigation, we evaluated the developed CNN-GAP model using similar produce items such as green squash and Armenian cucumber, which are comparable to regular cucumbers in terms of shape, size, and color (Figure 7). This evaluation utilized 60 samples of green squash and 60 samples of Armenian cucumber (20 samples per class). The results demonstrated that our CNN-GAP model exhibited good generalization capabilities for these unknown samples. Specifically, the model yielded promising classification performance for the green squash samples, comparable to the results obtained for field cucumbers. However, for the defective Armenian cucumber samples, the model’s performance was comparatively poorer. The overall classification accuracy for green squash and Armenian cucumber was 91% and 88%, respectively. Furthermore, the F1-score across all classes of green squash exceeded 84%, while the F1-score for the defective Armenian cucumber class was 78%. The lower performance for the defective Armenian cucumber samples may be attributed to the different surface patterns exhibited by this produce item compared to regular field cucumbers. 

## 4. Conclusion 

tures, particularly the CNN with a GAP layer, demonstrated superior performance in terms of model structure, efficiency, and overall evaluation metrics. 

These findings underscore the potential of the proposed GAP method for efficient and automatic cucumber classification, offering a significant improvement in the accurate detection of cucumbers within industrial settings. The results of the regularization analysis showed no substantial changes with respect to the dropout factor; however, the number of neurons in the hidden layers had a profound effect on the performance of the networks, with the best results obtained when utilizing 64 neurons in the hidden layer. While the developed model demonstrated favorable results in cucumber classification, it is suggested that future research should explore the utilization of other wellestablished classifiers, such as SVM and K-nearest neighbors (KNNs), in addition to ANNs, and subsequently compare their performance outcomes with the present study. 

## Data Availability Statement 

The data that support the findings of this study are available on request from the corresponding authors. The data are not publicly available due to privacy or ethical restrictions. 

The ability to identify sound cucumbers and differentiate them from defective or abnormal specimens is essential for the food industry. Conversely, mechanical sorting methods are limited to segregating produce solely based on size, while traditional image processing techniques often require extensive feature engineering and do not necessarily provide highly accurate results. In this study, we investigated the capability of the state-of-the-art pretrained InceptionResNetV2 model, as well as two improved CNN architectures that incorporated different flattening layers, including FCL and GAP, in classifying cucumbers into three distinct classes: sound, defective, and curved. By optimizing the hyperparameters of the CNN models and comparing the two flattening methods, we found that the proposed architec- 

## Conflicts of Interest 

The authors declare no of interest. 

## Author Contributions 

Conceptualization: S.H.G. and H.B.; methodology: S.H.G. and H.B.; software: H.B.; validation: H.B.; data curation: S.H.G.; writing–original draft preparation: S.H.G. and H.B.; writing–review and editing: H.B. and J.A.P.; supervision: H.B. All authors have read and agreed to the published version of the manuscript. 

Journal of Food Processing and Preservation 

9 

## Funding 

This study was funded by the Bu-Ali Sina University (grant number: 1003351). 

## References 

- [1] FAOSTAT, “Crops production data,” December 2023, http:// wwwfaoorg/faostat/en/#data/QC. 

- [2] S. W. Kang, K. J. Lee, and H. Y. Lee, “Nondestructive cucumber quality evaluation system using machine vision,” Key Engineering Materials, vol. 321-323, pp. 1205–1208, 2006. 

- [3] C. Q. Jin and Z. Y. Cai, “A circular arc approximation algorithm for cucumber classification with image analysis,” Postharvest Biology and Technology, vol. 165, article 111184, 2020. 

- [4] H. Cen, Y. He, and R. Lu, “Hyperspectral imaging-based surface and internal defects detection of cucumber via stacked sparse auto-encoder and convolutional neural network,” in 2016 ASABE annual international meeting (p. 1), American Society of Agricultural and Biological Engineers, 2016. 

- [5] Z. Liu, Y. He, H. Cen, and R. Lu, “Deep feature representation with stacked sparse auto-encoder and convolutional neural network for hyperspectral imaging-based detection of cucumber defects,” Transactions of the ASABE, vol. 61, no. 2, pp. 425– 436, 2018. 

- [6] H. Zhu, L. Deng, D. Wang, J. Gao, J. Ni, and Z. Han, “Identifying carrot appearance quality by transfer learning,” Journal of Food Process Engineering, vol. 42, no. 6, article e13187, 2019. 

- [7] N. O’Mahony, S. Campbell, A. Carvalho et al., “Deep Learning vs. Traditional Computer Vision,” in Advances in Computer Vision. CVC 2019. Advances in Intelligent Systems and Computing, K. Arai and S. Kapoor, Eds., vol. 943, Springer, Cham, 2020. 

- [8] M. D. Zeiler and R. Fergus, “Visualizing and Understanding Convolutional Networks,” in Computer Vision – ECCV 2014. ECCV 2014. Lecture Notes in Computer Science, D. Fleet, T. Pajdla, B. Schiele, and T. Tuytelaars, Eds., vol. 8689, Springer, Cham, 2014. 

- [9] P. Ziyaee, V. Farzand Ahmadi, P. Bazyar, and E. Cavallo, “Comparison of different image processing methods for segregation of peanut (Arachis hypogaea L.) seeds infected by aflatoxin-producing fungi,” Agronomy, vol. 11, no. 5, p. 873, 2021. 

- [10] R. Azadnia, M. M. Al-Amidi, H. Mohammadi, M. A. Cifci, A. Daryab, and E. Cavallo, “An AI based approach for medicinal plant identification using deep CNN based on global average pooling,” Agronomy, vol. 12, no. 11, p. 2723, 2022. 

- [11] D. Q. Thuyet, Y. Kobayashi, and M. Matsuo, “A robot system equipped with deep convolutional neural network for autonomous grading and sorting of root-trimmed garlics,” Computers and Electronics in Agriculture, vol. 178, p. 105727, 2020. 

- [12] Q. Su, N. Kondo, D. F. Al Riza, and H. Habaragamuwa, “Potato quality grading based on depth imaging and convolutional neural network,” Journal of Food Quality, vol. 2020, Article ID 8815896, 9 pages, 2020. 

- [13] A. Jahanbakhshi and K. Kheiralipour, “Evaluation of image processing technique and discriminant analysis methods in postharvest processing of carrot fruit,” Food Science & Nutrition, vol. 8, no. 7, pp. 3346–3352, 2020. 

- [14] Y. S. Gan, S. H. Luo, C. H. Li, S. W. Chung, S. T. Liong, and L. K. Tan, “An automated cucumber inspection system based 

on neural network,” Journal of Food Process Engineering, vol. 45, no. 9, article e14069, 2022. 

- [15] K. Kheiralipour and A. Pormah, “Introducing new shape features for classification of cucumber fruit based on image processing technique and artificial neural networks,” Journal of Food Process Engineering, vol. 40, no. 6, article e12558, 2017. 

- [16] D. M. Tax and R. P. Duin, “Using two-class classifiers for multiclass classification,” 2002 International Conference on Pattern Recognition, 2002, pp. 124–127, Quebec City, QC, Canada, August 2002. 

- [17] M. Momeny, A. Jahanbakhshi, K. Jafarnezhad, and Y. D. Zhang, “Accurate classification of cherry fruit using deep CNN based on hybrid pooling approach,” Postharvest Biology and Technology, vol. 166, article 111204, 2020. 

- [18] S. Park and N. Kwak, “Analysis on the Dropout Effect in Convolutional Neural Networks,” in Computer Vision – ACCV 2016. ACCV 2016. Lecture Notes in Computer Science, S. H. Lai, V. Lepetit, K. Nishino, and Y. Sato, Eds., vol. 10112, Springer, Cham, 2017. 

- [19] S. Liang, Y. Khoo, and H. Yang, “Drop-activation: implicit parameter reduction and harmonious regularization,” Communications on Applied Mathematics and Computation, vol. 3, no. 2, pp. 293–311, 2021. 

- [20] Y. Yang, L. Deng, S. Wu, T. Yan, Y. Xie, and G. Li, “Training high-performance and large-scale deep neural networks with full 8-bit integers,” Neural Networks, vol. 125, pp. 70–82, 2020. 

- [21] F. Yuesheng, S. Jian, X. Fuxiang et al., “Circular fruit and vegetable classification based on optimized GoogLeNet,” IEEE Access, vol. 9, pp. 113599–113611, 2021. 

- [22] J. Xie, R. Liu, J. Luttrell, and C. Zhang, “Deep learning-based analysis of histopathological images of breast cancer,” Frontiers in Genetics, vol. 10, article 426920, 2019. 

- [23] F. Shahidi, S. M. Daud, H. Abas, N. A. Ahmad, and N. Maarop, “Breast cancer classification using deep learning approaches and histopathology image: a comparison study,” IEEE Access, vol. 8, pp. 187531–187552, 2020. 

- [24] A. Taner, M. T. Mengstu, K. Ç. Selvi et al., “Multiclass apple varieties classification using machine learning with histogram of oriented gradient and color moments,” Applied Sciences, vol. 13, no. 13, p. 7682, 2023. 

- [25] S. K. Vidyarthi, S. K. Singh, H. W. Xiao, and R. Tiwari, “Deep learnt grading of almond kernels,” Journal of Food Process Engineering, vol. 44, no. 4, article e13662, 2021. 

- [26] A. Nasiri, A. Taheri-Garavand, and Y. D. Zhang, “Image-based deep learning automated sorting of date fruit,” Postharvest Biology and Technology, vol. 153, pp. 133–141, 2019. 

- [27] K. Albarrak, Y. Gulzar, Y. Hamid, A. Mehmood, and A. B. Soomro, “A deep learning-based model for date fruit classification,” Sustainability, vol. 14, no. 10, p. 6339, 2022. 

- [28] J. Choe and H. Shim, “Attention-based dropout layer for weakly supervised object localization,” 2019 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR), 2019, pp. 2219–2228, Long Beach, CA, USA, June 2019. 

- [29] G. Luo, S. Dong, K. Wang, and H. Zhang, “Cardiac left ventricular volumes prediction method based on atlas location and deep learning,” 2016 IEEE International Conference on Bioinformatics and Biomedicine (BIBM), 2016, pp. 1604– 1610, Shenzhen, China, December 2016. 

- [30] A. P. Piotrowski, J. J. Napiorkowski, and A. E. Piotrowska, “Impact of deep learning-based dropout on shallow neural 

Journal of Food Processing and Preservation 

10 

   - networks applied to stream temperature modelling,” EarthScience Reviews, vol. 201, article 103076, 2020. 

- [31] S. S. Kadam, A. C. Adamuthe, and A. B. Patil, “CNN model for image classification on MNIST and fashion MNIST dataset,” Journal of Scientific Research, vol. 64, no. 2, pp. 374–384, 2020. 

- [32] K. Li, Y. Jin, M. W. Akram, R. Han, and J. Chen, “Facial expression recognition with convolutional neural networks via a new face cropping and rotation strategy,” The Visual Computer, vol. 36, no. 2, pp. 391–404, 2020. 

- [33] M. Mostafa Elshamy, A. Nikolaevich Tiraturyan, E. Vladimirovna Uglova, and M. Zakaria Elgendy, “Comparison of feed-forward, cascade-forward, and Elman algorithms models for determination of the elastic modulus of pavement layers,” in Proceedings of the 2021 4th International Conference on Geoinformatics and Data Analysis, pp. 46–53, ICGDA, 2021. 

- [34] J. Li, Y. Han, M. Zhang, G. Li, and B. Zhang, “Multi-scale residual network model combined with global average pooling for action recognition,” Multimedia Tools and Applications, vol. 81, no. 1, pp. 1375–1393, 2022. 

- [35] A. Al-Sabaawi, H. M. Ibrahim, Z. M. Arkah, M. Al-Amidie, and L. Alzubaidi, “Amended convolutional neural network with global average pooling for image classification,” in International conference on intelligent systems design and applications, pp. 171–180, Springer International Publishing, Cham, 2021. 

- [36] Q. Yan, B. Yang, W. Wang, B. Wang, P. Chen, and J. Zhang, “Apple leaf diseases recognition based on an improved convolutional neural network,” Sensors, vol. 20, no. 12, p. 3535, 2020. 

- [37] S. S. Pandi, A. Senthilselvi, J. Gitanjali, K. ArivuSelvan, J. Gopal, and J. Vellingiri, “Rice plant disease classification using dilated convolutional neural network with global average pooling,” Ecological Modelling, vol. 474, article 110166, 2022. 

- [38] J. Mairal, P. Koniusz, Z. Harchaoui, and C. Schmid, “Convolutional kernel networks,” Advances in Neural Information Processing Systems, vol. 27, 2014. 

