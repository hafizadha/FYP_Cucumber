**Bulletin of Electrical Engineering and Informatics** Vol. 10, No. 6, December 2021, pp. 3432~3433 ISSN: 2302-9285, DOI: 10.11591/eei.v10i6.3096 

 3432 

## **Cucumber disease recognition using machine learning and transfer learning** 

## **Md. Jueal Mia, Syeda Khadizatul Maria, Shahrun Siddique Taki, Al Amin Biswas** 

Department of Computer Science and Engineering, Daffodil International University, Dhaka, Bangladesh 

**Article Info ABSTRACT** _**Article history:**_ Cucumber is grown, as a cash crop besides it is one of the main and popular vegetables in Bangladesh. As Bangladesh's economy is largely dependent on Received Jun 3, 2021 the agricultural sector, cucumber farming could make economic and Revised Aug 19, 2021 productivity growth more sustainable. But many diseases diminish the Accepted Oct 12, 2021 situation of cucumber. Early detection of disease can help to stop disease from spreading to other healthy plants and also accurate identifying the disease will help to reduce crop losses through specific treatments. In this paper, we have _**Keywords:**_ presented two approaches namely traditional machine learning (ML) and CNN-based transfer learning. Then we have compared the performance of the Cucumber diseases applied techniques to find out the most appropriate techniques for recognizing k-means clustering cucumber diseases. In our ML approach, the system involves five steps. After Machine learning collecting the image, pre-processing is done by resizing, filtering, and MobileNetV2. contrast-enhancing. Then we have compared various ML algorithms using k- Recognition means based image segmentation after extracted 10 relevant features. Transfer learning Random forest gives the best accuracy with 89.93% in the traditional ML approach. We also studied and applied CNN-based transfer learning to investigate the further improvement of recognition performance. Lastly, a comparison among various transfer learning models such as InceptionV3, MobileNetV2, and VGG16 has been performed. Between these two approaches, MobileNetV2 achieves the highest accuracy with 93.23%. 

_This is an open access article under the CC BY-SA license._ 

## _**Corresponding Author:**_ 

Md. Jueal Mia Department of Computer Science and Engineering Daffodil International University Dhaka, Bangladesh Email: mjueal02@gmail.com 

## **1. INTRODUCTION** 

The agricultural sector in Bangladesh dominant an important role in the process of driving economic growth. It contributes 19.6% to the national GDP and provides 63% of employment for the population of Bangladesh [1]. But one of the factors affecting agricultural production is the plant disease that restricts the growth of plants and causes major economic losses. Therefore, it is important to recognize plant disease's visual signs in the initial phase to avoid transmitting the disease to healthy plants and to correctly diagnose plant disease. 

Cucumber ( _Cucumis sativus_ ), in the Cucurbitaceae gourd family, is a widely cultivated crop that is one of Bangladesh's most popular vegetables. It is the fourth most extensively grown food crop in the world. [2]. A fresh and healthy cucumber provides vitamins, iron, calcium, niacin, thiamine, fibers and phosphorus, and minerals with a cool and refreshing taste [3]. But diseases in cucumber affect the growth of plants which may reduce the quality and productivity. The major cause of these diseases are pathogenic viruses, fungus, and bacteria. Most of the diseases are contagious and deadly which causes the spread of the disease to the healthy 

_**Journal homepage** : http://beei.org_ 

ISSN: 2302-9285  3433 

Bulletin of Electr Eng & Inf 

plant and damages the plant in quality and quantity. So early detection is essential to prevent the spread of disease. Cucumber diseases recognition by traditional methods are slow, expensive, laborious, and timeconsuming in large farms. Besides, to consult with experts, farmers may need to travel long in some developing countries as well as rural areas in Bangladesh. On the other hand, experts may not be able to go to the local area at right time. 

Research in agriculture along with the development of a computer vision approach as well as pattern recognition has solved many natural limitations. The application of computer vision has proven to play an signitficant role in agriculture field. Computer vision first began at the beginning of the 1970s which was meant to mimic human sight and endowing a robot with intelligent behavior [4]. In agriculture, computer vision uses a technique to monitor plant health including the detection of pests, diseases, and weeds through the computer eye instead of naked-eye observation. 

This paper explores the process of computer vision technology with traditional machine learning (ML) and CNN based transfer learning and comparing these two techniques to automatically recognize with the best accuracy of cucumber disease - downy mildew, powdery mildew, mosaic virus, belly rot, scab, and pythium fruit rot (Cottony leak). 

Several researchers have begun to work in the agricultural field on crop disease detection and recognition with the help of advanced technologoy. Therefore, several approaches have been presented to solve this problem such as support vector machine (SVM), artificial neural network (ANN), convolutional neural network (CNN), transfer learning (TL), sparse representations classification (SRC), global-local Singular value decomposition (GL-SVD), global pooling dilated CNN (GPDCNN), and Hyperspectral imaging (HSI). The different types of research methodology have been developed to recognize cucumber diseases are described in the various paper will be discussed here. 

Zhou _et al_ . [5] have introduced the image preprocessing technique and SVM for classification. The accuracy of cucumber downy mildew in their system is 90.00%. Three types of cucumber disease recognition were considered in [6]. The image processing technology was used in their experimental results like removing noise, lesion segmentation, smoothing and graying. Then shape, color, and texture features were extracted and later classified using minimum distance. The average recognition of correct rate got more than 96.00%. Using hyperspectral imaging technology [7], studied cucumber downy mildew disease where enhancement, binarization, corrosion, and expansion treatments are carried out for the fusion image to make the spot characteristic clearer. Their algorithm demonstrated overall detection accuracy of 90.00%. Pawar _et al._ [8] developed a system using image processing techniques including nine texture feature extraction using not only GLCM but also first-order statistical moments methods. Then artificial neural network was used for classification. They focused on three classes i.e. powdery mildew, and downy mildew, and healthy plant. Their system achieved an accuracy rate of classification is 80.45%. Youwen _et al._ [9] using computer image processing and SVM introduced a new method of cucumber leaf diseases. The experimental results showed that for cucumber diseased leaf image recognition, SVM is better than neural networks, and also using the shape and texture features, the recognition accuracy is better than just using the shape feature. Khan _et al._ [10] have described an improved saliency method and deep features selection. Here, they utilized five types of cucumber disease. They achieved an average recognition rate of 98.08% in 10.52 seconds. This improved method consists of five steps where deep features are extracted using VGG19 taking 2000 features and finally classification using SVM. Zhang _et al._ [11] demonstrated the recognition of seven types of diseases in cucumber plant leaves. Here they used the _K_ -means clustering algorithm for the segmentation of the region of disease. Combined shape and color features are extracted from lesion information and then classified using sparse representation (SR). Their method reached an overall accuracy of 85.7%. Zhang _et al._ [12] offered a procedure for the identification and classification of cucumber disease on the basis of fusing superpixel clustering, hybrid action of EM algorithm, and classification using SVMs and achieved accuracy above 90.00%. Ma _et al._ [13] constructed 1184 images data for four cucumber disease. They applied a deep convolutional neural network (CNN). They proved that the performance of DCNN considerably better than conventional classifiers (random forest (RF) and SVM) where the recognition accuracy of their proposed method was 93.4%. Zhang and Wang [14] used global-local singular values to extract features and constituting the key-point vector and finally applied SVM to classify cucumber disease. But the main drawback of their new proposed method is that extracts the singular values of a few sub-blocks, needs more computational efforts. Zhang _et al._ [15] also have proposed a solution for identifying six common cucumber plant diseases by using global pooling dilated CNN. This approach has a disease recognition accuracy rate of over 94.00 percent. Zhang _et al._ [16] used the current state-of-the-art method transfer learning with EfficientNet. They have developed a classification model for the four types of cucumber disease and achieved model accuracy is 97.00%. They also proved that the most effective method for their study is EfficientNet-B4. 

_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

3434  

ISSN: 2302-9285 

## **2. RESEARCH METHOD** 

This section has divided into four sub-sections named as data description and augmentation, system overview, conventional ML approach, and CNN based transfer learning. The details of the section has listed below. 

## **2.1.  Data description and augmentation** 

**==> picture [443 x 127] intentionally omitted <==**

**----- Start of picture text -----**<br>
Some major diseases caused by viruses, bacteria, fungi, nematode, and some non-infectious diseases<br>has affected cucumber [17]. These diseases include downy mildew, powdery mildew, mosaic virus, belly rot,<br>scab, and pythium fruit rot (Cottony leak) are used in this work for identification and classification. Sample<br>images of cucumber disease affected has shown in Figure 1.<br>ae hee os ad =<br>(a)  (b)  (c)  (d)  (e)  (f)<br>**----- End of picture text -----**<br>


Figure 1. Common cucumber disease in Bangladesh, (a) downy mildew, (b) powdery mildew, (c) mosaic virus, (d) belly rot, (e) scab, (f) cottony leak 

The main reason to use data augmentation in this study is to train the ML models or transfer learning model on more data. Data augmentation techniques can expand the insufficient amount of training data by adding slightly modified on already existing data. The commonly used data augmentation techniques are flipping, rotation, cropping, shifting, scaling, translation, noise, and color jittering. In our work, we selected different methods of data augmentation such as rotation, shifting, shearing, zooming, and flipping to our original dataset. For rotation, a random angle generated from -40 and 40 degrees were set to the images. The images were shifted via width and height range arguments along _X_ -axis and _Y_ -axis by 20%. The images were also sheared by 20% and for zooming, they were zoom-in or zoom-out by 20%. For flipping, we set it horizontally. From the field level, we have collected 525 images data of cucumber. After augmenting the data, we have total 4200 images data. We have partitioned this dataset into train, validation, and test set. Total 20% data has kept for the testing purpose. Among the rest of the 80% data, 20% data used for the validation of the models and the remaining data is for training of the models. 

## **2.2.  System overview** 

The proposed system for recognizing cucumber diseases is shown in Figure 2. The system used the proposed technique of disease recognition. The user needs to send the cucumber disease image to the expert system. The system will process the input image and then will apply different image processing algorithms. After analyzing the image with a qualified and training dataset, the system will provide the name of the disease that will be sent to the user device. 

Figure 2. Proposed expert system for cucumber disease recognition 

Bulletin of Electr Eng & Inf, Vol. 10, No. 6, December 2021 :  3432 – 3443 

 3435 

ISSN: 2302-9285 

Bulletin of Electr Eng & Inf 

## **2.3.  Conventional machine learning approach** 

We have used both the concept of conventional ML approach for cucumber disease recognition. In the agricultural field, ML has developed many applications and tools to help farmers improve productivity by feeding machine-learning systems with the acquired data collection. A review paper showed that ML has been applied in multiple agricultural sectors such as crop management, yield prediction, livestock management, disease detection, water management, and soil management [18]. So it is mostly used to increase crop productivity and quality. In our work, our approach proposes a method for recognition of cucumber disease using ML is presented in Figure 3. 

Figure 3. Flow diagram for cucumber disease recognition by ML approach 

Image acquisition is the first stage of any vision system which the process of retrieving an image from a source. If the image has not been obtained satisfactorily, then the expected outcome may not be achieved. After the image has been acquired, it can be processed through various methods of processing to perform a specific vision-related task. In this work, we have collected about 6 disease images of cucumber. The collected images also include healthy. 

It can be difficult to obtain good results by relying solely on the raw images. Processing performed on collected raw data to make it for another processing operation is referred to as data preprocessing [19]. So in the second step, this image preprocessing is done to improve the image of intelligibility. In this research, image preprocessing mainly includes image resizing, image filtering, contrast enhancement, and color space conversion. 

- Resizing images are needed for further operation of images. 

- Image filtering (noise removal, smoothing of images) is done by using various filtering techniques. 

- Contrast enhancement is a technique to improve image quality with clear visibility of image features. The technique we use for contrast enhancement is histogram equalization. 

Image segmentation is a method of dividng a visual image into data several segments and turning it into something that easier to interpret by simplifying its representation. The _K_ -means clustering technique has used to segment the image in this study. _K_ -means is very simple to implement and also gives better results proven by Mia [20] and Habib [21]. The first step is to convert processed RGB images into _L*a*b*_ color space where _L_ is luminosity layer ' _L*_ ' and _a*b*_ is chromaticity-layer. Since RGB color space is highly devicedependent, and _L*a*b*_ space is a device independent space, this conversion is necessary. To start, we must convert RGB image pixels to CIE XYZ tri-stimulus color values as described in [22]. The conversion of RGB to XYZ is shown in (1). 

**==> picture [389 x 31] intentionally omitted <==**

The conversion of XYZ to L*a*b* [20] is given as shown in (1)-(5). 

**==> picture [391 x 116] intentionally omitted <==**

where, 

_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

3436  

ISSN: 2302-9285 

**==> picture [391 x 32] intentionally omitted <==**

The ' _a*_ ' and ' _b*_ ' layers contain all of the color information, and _K_ -means clustering is used in segmentation to label each pixel and segment the image by color in the ' _a*b*_ ' space. Euclidean distances are used to calculate the difference between two colors. If d (a, b) is the euclidean distance where _a_ , _b_ is two-pixel points then the euclidean distance is presented by (6) is given as (6). 

**==> picture [391 x 13] intentionally omitted <==**

Extraction of features of an image is an important process after segmentation to extract the information for the identification of a disease. The extraction of features is essential for identifying disease because it provides key information about its visual representation. In our work, we only focus on texture analyses and statistical features. Texture features such as contrast, energy, homogeneity, correlation, and entropy were extracted using the GLCM. And for statistical features such as mean, skewness, standard deviation, variance, and kurtosis are also extracted from the images. These features are defined by (7)-(16). 

|osis are also extracted from the images. These features are defined by (7)-(16).||
|---|---|
|Contrast: ∑|𝑖−𝑗|2<br>𝑖,𝑗<br>𝑝(𝑖, 𝑗)|(7)|
|Correlation:∑<br>(𝑖−𝜇𝑖)(𝑗−𝜇𝑗)𝑝(𝑖,𝑗)<br>𝜎𝑖𝜎𝑗<br>𝑖,𝑗<br>|(8)|
|Energy:∑<br>𝑝(𝑖, 𝑗)2<br>𝑖,𝑗|(9)|
|Homogeneity:∑<br>𝑝(𝑖,𝑗)<br>1+|𝑖−𝑗|<br>𝑖,𝑗|(10)|
|Mean:𝑚= ∑<br>𝑥𝑖𝑝(𝑥𝑖)<br>𝐿−1<br>𝑖=0|(11)|
|Standard deviation:𝑠= √{∑<br>[(𝑥𝑖−𝑚)2𝑝(𝑥𝑖)]<br>𝐿−1<br>𝑖=0<br>}|(12)|
|Entropy:∑<br>(𝑝(𝑥𝑖) 𝑙𝑜𝑔2𝑝(𝑥𝑖))<br>𝐿−1<br>𝑖=0|(13)|
|Variance:∑<br>[(𝑥𝑖−𝑚)2𝑝(𝑥𝑖)]<br>𝐿−1<br>𝑖=0|(14)|
|Kurtosis:<br>1<br>𝑆𝑘<br>∑<br>(𝑥𝑖−𝑚)𝑘𝑝(𝑥𝑖)<br>𝐿−1<br>𝑖=0|(15)|
|Skewness:<br>1<br>𝑆3<br>∑<br>(𝑥𝑖−𝑚)3𝑝(𝑥𝑖)<br>𝐿−1<br>𝑖=0|(16)|



Image classification is a technique for categorizing images into predefined classes based on various image features. In this study after extracting 10 features, the classification is performed and compared various classifiers. In our proposed system, there are 7 predefined classes: Belly Rot, Cottony Leak, Mosaic, Scab, Powdery Mildew, Downy Mildew, and Healthy one. RF is a predictive model for classification tasks that is simple, most flexible, and well suited to multiclass problems similar to our datasets. The RF takes each of the nodes of the tree's prediction and predicts the final output based on the majority votes. In our study, RF performs better than the other ML approaches. From RF, we have achieved higher accuracy of 89.93 %. 

## **2.4.  CNN based transfer learning** 

We have also used transfer learning for cucumber disease recognition. Flow diagram of CNN based transfer learning to recognize the cucumber diseases is shown in Figure 4. The main objective of this paper is to improve the accuracy of disease identification. Although we have achieved good accuracy through a ML approach but to understand the performance of the traditional ML approaches compared to other existing approaches, we also studied transfer learning of plant disease identification and considered choosing the concept of transfer learning. Transfer learning is a method that usually consists of models that have gained knowledge through working on a problem from one domain in different but similar domains when there is limited training data [23]. In recent years, transfer learning has shown its effectiveness in classification problems and it has arisen as a novel learning method for plant disease identifications. There is a variety of models in transfer learning but we have used and compared three pre-trained models - InceptionV3, MobileNetV2, and VGG16 for our work. 

Bulletin of Electr Eng & Inf, Vol. 10, No. 6, December 2021 :  3432 – 3443 

ISSN: 2302-9285  3437 

Bulletin of Electr Eng & Inf 

Figure 4. Flow diagram of CNN based transfer learning to recognize the cucumber diseases 

The dataset has been divided into two sets: training sets and testing set with an 80:20 ratio. We have again partitioned the training set into training and validation set. Total 20% of the data from the training set has kept for the validation for the model. In this study, we have seven classes consisted of six diseases of cucumber and one healthy class. So we used the cross-entropy loss function as it is used in multi-class classification tasks. To train, Adam optimization was used with a default learning rate of 0.001. The softmax function is applied as the activation function. Some hyperparameter like: batch size 32, epoch 30, and pretrained ImageNet weights are also set to train. MobileNetV2 gives the highest accuracy of 93.23%. 

To implement, we used the pre-trained weight of the architectures on the imagenet dataset of 1000 classes. The details of MobileNet architecture for the ImageNet dataset has been explained by Rahman [24]. As we worked on seven classes, so for the training purpose, we discarded 1000 neurons from the output layer and added 7 neurons in the output layer. We made all the layers trainable when we performed transfer learning with MobileNet architecture. To reduce the overfitting, we used a dropout layer with rate of 0.5. 

## **3. RESULTS AND DISCUSSION** 

In this experimental study, six diseases of cucumber and one healthy class are considered. They are downy mildew, powdery mildew, mosaic virus, belly rot, scab, pythium fruit rot (Cottony leak), and healthy plant. Here, we have used two different approaches for cucumber disease recognition. The first is a traditional ML approach, and the second is a CNN-based transfer learning approach, which yielded the best results in terms of cucumber disease recognition. 

The very first step we followed is to image acquisition. In the ML approach, image preprocessing is performed through image resizing, filtering, and contrast-enhancing after collecting the images. The RGB image is converted into _L*a*b*_ color space using color space conversion. To extract the feature, the diseaseaffected segment is chosen from the three clustered images using _K_ -means clustering with _k_ =3. Using two feature sets- 5 texture and 5 statistical features are retrieved from segmented images. Then various classifiers like RF, IBk, and KStar are used and also compared for classification to understand the individual model's performance. The stepwise effect of changes from image acquisition to image segmentation is depicted in detail in Figure 5. The value of extracted features is illustrated from a pair of two diseased cucumber presented in Figure 6. 

However, we got good results in the ML approach but for the better performance, we also studied transfer learning. When it comes to transfer learning, first, we augmented data then we divided the data into three different sets named train, validation and test set into a specific ratio, e.g., 60% for training, 20% for validation and 20% for testing purpose. After data augmentation, three of the pre-trained models are applied. 

We have analyzed the performance of the traditional ML approach and CNN-based transfer learning approach through the performance metrics of a classification model [25]. We plotted the confusion matrix generated by each of the model. The multiclass confusion matrix, _M_ is an n * n square matrix that has _n_ rows and _n_ columns, totaling _n[2]_ entries [26]. Each model produces a 7*7 confusion matrix as we have worked on seven classes. Performance evaluation matrices for multiclass confusion matrix is shown in [27]. The following formula is used to calculate the performance evaluation metrics in percentage: accuracy, precision, specificity, sensitivity, FNR, and FPR. 

_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

3438  

ISSN: 2302-9285 

**==> picture [348 x 629] intentionally omitted <==**

**----- Start of picture text -----**<br>
Original Image  Resized Image  Contrast-Enhanced  Segmented<br>Type<br>y EN , rm - , eA Image  . vat Image  Te ew<br>Downy Mildew<br>ae ~ SS ~~ > vw? <a a gee<br>2<br>> ~~ = #<br>Powdery Mildew<br>it =ae Set -ae + ame *fx nA ve - -<br>Mosaic Virus<br>et =ae i= ssa 2at. x Sa) J * £H<br>a = ly<br>_ — a = Belly Rot<br>OS ee gees act<br>Scab<br>Cottony Leak<br>¢ 42"eel~.— Fa. 2¢ely 42"eer~.. Eai=~ =is eSFi rs<br>Fresh<br>Figure 5. Stepwise effect in Machine Learning process<br>(1.09,0.78,0.81,0.96,16.17,55.05,<br>Downy Mildew Downy Mildew<br>1.31,2943.33,12.76,3.36)<br>>> RETen -Sa> aokey8 6*<br>a= ~ Lint ~~ ™ 6,<br>(0.51,0.93,0.65,0.95,27.45,64.10,<br>Downy Mildew .it |Ss> ae. 2.23,3860.39,6.65,2.24)  Powdery Mildew<br>s * » 7 &<br>e. ~'-.2 wen +<br>ee wall? (0.41,0.93,0.68,0.97,25.31,59.54,<br>Belly Rot  Belly Rot<br>1.91,3307.75,6.25,2.17)<br>wt<br>A eS ™ . (0.78,0.77,0.66,0.95,17.61,44.58,<br>Belly Rot  Mosaic Virus<br>1.95,1714.03,9.75,2.70)<br>%! ay a<br>(a)   (b)   (c)   (d)  (e)<br>**----- End of picture text -----**<br>


Figure 6. The value of extracted features is illustrated from a pair of two diseased cucumber images where two are correctly classified and the other two are incorrectly classified, (a) actual disease class, (b) acquired image, (c) image after segmentation, (d) extracted feature vector, (e) recognized disease 

Bulletin of Electr Eng & Inf, Vol. 10, No. 6, December 2021 :  3432 – 3443 

 3439 

ISSN: 2302-9285 

Bulletin of Electr Eng & Inf 

|of Electr Eng|of Electr Eng|g|& Inf<br>ISSN: 2302-9285<br><br>34|
|---|---|---|---|
|Accuracy=(<br>𝑇<br>Precision=(<br>𝑇<br>Specificity=(<br>Sensitivity=(<br>FNR=(<br>𝐹𝑁<br>𝑇𝑃+𝐹𝑁<br>FPR=(<br>𝐹𝑃<br>𝐹𝑃+𝑇𝑁|||𝑇𝑃+𝑇𝑁<br>𝑃+𝐹𝑃+𝐹𝑁+𝑇𝑁<br>× 100) %<br>(17)<br>𝑇𝑃<br>𝑃+𝐹𝑃<br>× 100) %<br>(18)<br><br>𝑇𝑁<br>𝐹𝑃+𝑇𝑁<br>× 100) %<br>(19)<br><br>𝑇𝑃<br>𝑇𝑃+𝐹𝑁<br>× 100) %<br>(20)<br><br>× 100) %<br>(21)<br><br>× 100) %<br>(22)|
|||𝑇<br>||
||𝑇𝑃+𝐹𝑁<br><br>𝐹𝑃|||
||𝐹𝑃+𝑇𝑁|||



In Table 1, the generated confusion matrix for each of the applied models has been shown. Here, ‘A’ denotes Belly Rot, ‘B’ denotes Pythium Fruit Rot, ‘C’ denotes Mosaic Virus, ‘D’ denotes Scab, ‘E’ denotes Powdery Mildew, ‘F’ denotes Downy Mildew and ‘G’ denotes Healthy. 

We have calculated several evaluation metrics using confusion matrix. From Table 2, it has emerged that with classification accuracy of 93.23%, MobileNetV2 has outperformed other approaches. Table 3 presents the results of class-wise metrics of RF for the individual class where it has observed that during the classification of the Downy Mildew class, the classifier RF achieved the maximum accuracy of 92.14%. The precision, specificity, sensitivity, FNR, and FPR for Downy Mildew class are 71.43%, 95.00%, 75.00%, 25.00%, and 5.00% respectively which are significant enough compared to other classes. 

Table 4 presents the results of class-wise evaluation metrics of IBk classifier for the individual class where it has observed that during the classification of the Downy Mildew class, the classifier IBk achieved the maximum accuracy of 91.43%. The precision, specificity, sensitivity, FNR, and FPR for Downy Mildew class are 72.22%, 95.83%, 65.00%, 35.00%, and 4.17% respectively which are significant enough compared to other classes. 

Table 5 presents the results of class-wise evaluation metrics of KStar classifier for the individual class where it has observed that during the classification of the Downy Mildew class, the classifier KStar achieved the maximum accuracy of 90.71%. The precision, specificity, sensitivity, FNR, and FPR for Downy Mildew class are 71.88%, 96.25%, 57.50%, 42.50%, and 3.75% respectively which are significant enough compared to other classes. 

Table 6 presents the results of class-wise evaluation metrics of InceptionV3 for the individual class where it has observed that during the classification of the Healthy class, the model InceptionV3 achieved the maximum accuracy of 95.71%. The precision, specificity, sensitivity, FNR, and FPR for Healthy class are 97.73%, 99.72%, 71.67%, 28.33%, and 0.28% respectively which are significant enough compared to other classes. 

Table 7 presents the results of class-wise evaluation metrics of MobileNetV2 for the individual class where it has observed that during the classification of the Downy Mildew class, the model MobileNetV2 achieved the maximum accuracy of 99.17%. The precision, specificity, sensitivity, FNR, and FPR for Downy Mildew class are 94.49%, 99.03%, 100.00%, 0.00%, and 0.97% respectively which are significant enough compared to other classes. 

Table 8 presents the results of class-wise evaluation metrics of VGG16 for the individual class where it has observed that during the classification of the Downy Mildew class, the model VGG16 achieved the maximum accuracy of 99.76%. The precision, specificity, sensitivity, FNR, and FPR for Downy Mildew class are 98.36%, 99.72%, 100.00%, 0.00%, and 0.28% respectively which are significant enough compared to other classes. 

Image processing methods for plant disease identification play an important role in agriculture, which is why it has become an important research topic. Researchers for disease recognition have proposed many techniques. Each of these techniques and algorithms has its own set of limitations and fails. However, some of them are appropriate for use in this field because of their strengths. Comparative performance of all the work for cucumber disease recognition has presented in Table 9. 

_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

3440  

ISSN: 2302-9285 

Table 1. Generated 7*7 confusion matrix 

||Table 1. Generated 7*7 confusion matrix|
|---|---|
||Model<br>Matrix<br>Random<br>forest<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>74<br>10<br>12<br>10<br>7<br>3<br>4<br>B<br>5<br>91<br>5<br>6<br>9<br>3<br>1<br>C<br>14<br>8<br>73<br>8<br>5<br>8<br>4<br>D<br>17<br>10<br>11<br>68<br>4<br>5<br>5<br>E<br>9<br>6<br>3<br>6<br>77<br>12<br>7<br>F<br>4<br>1<br>7<br>8<br>7<br>90<br>3<br>G<br>13<br>12<br>8<br>4<br>7<br>5<br>71<br>KStar<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>66<br>16<br>12<br>15<br>5<br>1<br>5<br>B<br>10<br>82<br>6<br>6<br>6<br>4<br>6<br>C<br>10<br>10<br>71<br>8<br>4<br>7<br>10<br>D<br>16<br>8<br>10<br>73<br>7<br>3<br>3<br>E<br>10<br>10<br>8<br>7<br>71<br>9<br>5<br>F<br>4<br>3<br>9<br>12<br>13<br>69<br>10<br>G<br>9<br>8<br>19<br>8<br>3<br>3<br>70<br>MobileNetV2<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>103<br>13<br>4<br>0<br>0<br>0<br>0<br>B<br>28<br>85<br>0<br>3<br>4<br>0<br>0<br>C<br>16<br>2<br>99<br>3<br>0<br>0<br>0<br>D<br>34<br>23<br>18<br>44<br>0<br>1<br>0<br>E<br>1<br>12<br>0<br>0<br>101<br>6<br>0<br>F<br>0<br>0<br>0<br>0<br>0<br>120<br>0<br>G<br>4<br>5<br>18<br>4<br>0<br>0<br>89<br>IBk<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>72<br>16<br>8<br>10<br>5<br>5<br>4<br>B<br>6<br>85<br>7<br>5<br>9<br>2<br>6<br>C<br>10<br>12<br>69<br>11<br>4<br>6<br>8<br>D<br>20<br>8<br>5<br>72<br>7<br>5<br>3<br>E<br>7<br>9<br>8<br>5<br>74<br>7<br>10<br>F<br>2<br>5<br>13<br>11<br>7<br>78<br>4<br>G<br>8<br>9<br>19<br>5<br>2<br>5<br>72<br>InceptionV3<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>30<br>44<br>3<br>42<br>0<br>0<br>1<br>B<br>11<br>72<br>13<br>2<br>15<br>7<br>0<br>C<br>1<br>17<br>94<br>5<br>1<br>1<br>1<br>D<br>17<br>35<br>6<br>59<br>0<br>3<br>0<br>E<br>0<br>2<br>0<br>0<br>77<br>41<br>0<br>F<br>0<br>0<br>0<br>0<br>1<br>119<br>0<br>G<br>0<br>4<br>13<br>17<br>0<br>0<br>86<br>VGG16<br>Predicted<br>Actual<br>A<br>B<br>C<br>D<br>E<br>F<br>G<br>A<br>60<br>41<br>7<br>11<br>0<br>0<br>1<br>B<br>43<br>52<br>1<br>5<br>17<br>2<br>0<br>C<br>12<br>2<br>91<br>6<br>0<br>0<br>9<br>D<br>46<br>8<br>20<br>45<br>1<br>0<br>0<br>E<br>0<br>10<br>0<br>0<br>110<br>0<br>0<br>F<br>0<br>0<br>0<br>0<br>0<br>120<br>0<br>G<br>4<br>3<br>22<br>1<br>0<br>0<br>90<br>Table 2. Performance evaluation metrics using six models|
|Model’s Name<br>Accuracy<br>Precision<br>Specificity<br>Sensitivity<br>FNR<br>FPR||
|Random Forest<br>89.93%<br>65.15%<br>94.13%<br>64.76%<br>35.24% 5.87%<br>IBk<br>89.19%<br>62.66%<br>93.69%<br>62.14%<br>37.86% 6.31%<br>KStar<br>88.50%<br>60.44%<br>93.29%<br>59.76%<br>40.24% 6.71%<br>InceptionV3<br>89.69%<br>65.93%<br>93.99%<br>63.93%<br>36.07% 6.01%<br>MobileNetV2<br>93.23%<br>79.92%<br>96.05%<br>76.31%<br>23.69% 3.95%<br>VGG16<br>90.75%<br>69.46%<br>94.60%<br>67.62%<br>32.38% 5.40%||



Bulletin of Electr Eng & Inf, Vol. 10, No. 6, December 2021 :  3432 – 3443 

ISSN: 2302-9285  3441 

Bulletin of Electr Eng & Inf 

Table 3. Class-wise evaluation metrics using Random Forest 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|87.14%|54.41%|91.39%|61.67%|38.33%|8.61%|
|Cottony Leak|90.95%|65.94%|93.47%|75.83%|24.17%|6.53%|
|Mosaic|88.93%|61.34%|93.61%|60.83%|39.17%|6.39%|
|Scab|88.81%|61.82%|94.17%|56.67%|43.33%|5.83%|
|Powdery Mildew|90.24%|66.38%|94.58%|64.17%|35.83%|5.42%|
|Downy Mildew|92.14%|71.43%|95.00%|75.00%|25.00%|5.00%|
|Healthy|91.31%|74.74%|96.67%|59.17%|40.83%|3.33%|



## Table 4. Class-wise evaluation metrics using IBk 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|87.98%|57.60%|92.64%|60.00%|40.00%|7.36%|
|Cottony Leak|88.81%|59.03%|91.81%|70.83%|29.17%|8.19%|
|Mosaic|86.79%|53.49%|91.67%|57.50%|42.50%|8.33%|
|Scab|88.69%|60.50%|93.47%|60.00%|40.00%|6.53%|
|Powdery Mildew|90.48%|68.52%|95.28%|61.67%|38.33%|4.72%|
|Downy Mildew|91.43%|72.22%|95.83%|65.00%|35.00%|4.17%|
|Healthy|90.12%|67.29%|95.14%|60.00%|40.00%|4.86%|



Table 5. Class-wise evaluation metrics using Kstar 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|86.55%|52.80%|91.81%|55.00%|45.00%|8.19%|
|Cottony Leak|88.93%|59.85%|92.36%|68.33%|31.67%|7.64%|
|Mosaic|86.55%|52.59%|91.11%|59.17%|40.83%|8.89%|
|Scab|87.74%|56.59%|92.22%|60.83%|39.17%|7.78%|
|Powdery Mildew|89.64%|65.14%|94.72%|59.17%|40.83%|5.28%|
|Downy Mildew|90.71%|71.88%|96.25%|57.50%|42.50%|3.75%|
|Healthy|89.40%|64.22%|94.58%|58.33%|41.67%|5.42%|



Table 6. Class-wise evaluation metrics using Inception-v3 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|85.83%|50.85%|95.97%|25.00%|75.00%|4.03%|
|Cottony Leak|82.14%|41.38%|85.83%|60.00%|40.00%|14.17%|
|Mosaic|92.74%|72.87%|95.14%|78.33%|21.67%|4.86%|
|Scab|84.88%|47.20%|90.83%|49.17%|50.83%|9.17%|
|Powdery Mildew|92.86%|81.91%|97.64%|64.17%|35.83%|2.36%|
|Downy Mildew|93.69%|69.59%|92.78%|99.17%|0.83%|7.22%|
|Healthy|95.71%|97.73%|99.72%|71.67%|28.33%|0.28%|



Table 7. Class-wise evaluation metrics using MobileNetV2 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|88.10%|55.38%|88.47%|85.83%|14.17%|11.53%|
|Cottony Leak|89.29%|60.71%|92.36%|70.83%|29.17%|7.64%|
|Mosaic|92.74%|71.22%|94.44%|82.50%|17.50%|5.56%|
|Scab|89.76%|81.48%|98.61%|36.67%|63.33%|1.39%|
|Powdery Mildew|97.26%|96.19%|99.44%|84.17%|15.83%|0.56%|
|Downy Mildew|99.17%|94.49%|99.03%|100.00%|0.00%|0.97%|
|Healthy|96.31%|100.00%|100.00%|74.17%|25.83%|0.00%|



Table 8. Class-wise evaluation metrics using VGG16 

|Class Name|Accuracy|Precision|Specificity|Sensitivity|FNR|FPR|
|---|---|---|---|---|---|---|
|Belly Rot|80.36%|36.36%|85.42%|50.00%|50.00%|14.58%|
|Cottony Leak|84.29%|44.83%|91.11%|43.33%|56.67%|8.89%|
|Mosaic|90.60%|64.54%|93.06%|75.83%|24.17%|6.94%|
|Scab|88.33%|66.18%|96.81%|37.50%|62.50%|3.19%|
|Powdery Mildew|96.67%|85.94%|97.50%|91.67%|8.33%|2.50%|
|Downy Mildew|99.76%|98.36%|99.72%|100.00%|0.00%|0.28%|
|Healthy|95.24%|90.00%|98.61%|75.00%|25.00%|1.39%|



_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

3442  

ISSN: 2302-9285 

Table 9. Comparative analysis of our work and existing work for cucumber disease recognition 

|Research workNumber<br>of class|Research workNumber<br>of class|Original<br>Dataset|Technique<br>Used|Segmentation<br>Algorithm|Feature<br>Set|Best Classifier|Accuracy|
|---|---|---|---|---|---|---|---|
|This paper|7|525|ML|K-means Clustering|10|MobileNetV2|93.23%|
||||TL|||||
|Zhou_et al_. [5]|2|320|ML|Gray level histogram|11|SVM|90.00%|
|Pixia_et al_. [6]|3|75|ML|Lesion segmentation|13|Minimum Distance|96.00%|
|Tian_et al_. [7]|2|20|HSI|NM|NM|NM|90.00%|
|Pawar_et al_. [8]|3|NM|ANN|NM|9|ANN|80.45%|
|Youwen_et al_. [9]|<br>2|40|ML|Statistic pattern recognition|NM|SVM|100.00%|
|Khan_et al_. [10]|5|940|ML|Sharif saliency-based segmentation|NM|SVM|98.08%|
|Zhang_et al._[11]|<br>7|420|ML|K-means Clustering|NM|Sparse Representation|<br>85.70%|
|||||||(SR)||
|Zhang_et al._[12]|<br>5|300|ML|Super pixels and EM|NM|SVM|90.00%|
|Ma_et al_. [13]|4|1184|Deep CNN|Comprehensive color feature with|NM|DCNN|93.40%|
|||||region growing||||
|Zhang_et al._[14]|<br>3|300|ML|Watershed algorithm|NM|SVM|92.00%|
|Zhang_et al_. [15]|<br>7|700|Global pooling|K-means Clustering|NM|GPDCNN|94.65%|
||||dilated CNN|||||
|Zhang_et al._[16]|<br>4|2816|TL|NM|NM|EfficientNet-B4-|97.00%|
|||||||Ranger||



*NM: Not Mentioned 

However, the performance of any method depends on the amount of data, hardware dependency, and computationally expensive. Though most of the techniques achieved good accuracy, in some paper [6], [7], [9] the amount of data is insufficient which could affect the model's training and the capacity to correctly recognize the diseases. Some studies [5]-[9], [14], [16] worked on very few diseases of cucumber. While some approaches, such as deep CNN, hyperspectral-imaging technology, CNN have good accuracy, they also have a high computational expense, hardware dependency, high cost. In comparison to other works, we can say that our method yields a better result. However, there is still some need for improvement. Therefore, the future works could be to increase datasets and work on a much broader variety of cucumber disease. 

## **4. CONCLUSION** 

Modern techniques such as automatic recognition of disease should be available to farmers so that they can give healthy and profitable cucumber crops. Our proposed solution will help farmers to grow more crops by detecting and identifying diseases easily that will ensure sustainable economic growth through increased quality and quantity of crops. Here, we compared traditional ML and transfer learning approaches. After capturing the images of cucumber, preprocessed was done by resizing, filtering, and contrast-enhancing. To segment the images, we choose k-means clustering. After segmented images, 10 features are extracted. In traditional ML, RF achieved high accuracy of 89.93%. To understand the performance compared to other approaches, we also investigated transfer learning. We found that the MobileNetV2 model of transfer learning achieves the highest accuracy with 93.23% among these two approaches. 

## **REFERENCES** 

- [1] “Nations Encyclopedia,” [Online]. Available: https://www.nationsencyclopedia.com/economies/Asia-and-thePacific/Bangladesh-AGRICULTURE.html [Last accessed on Oct 18, 2021] 

- [2] A. Lutfa, F. A. Happy and F. Yeasmin, "Production process and marketing system of cucumber: A socioeconomic study in Mymensingh district of Bangladesh," _SAARC Journal of Agriculture_ , vol. 17, no. 1, pp. 135-147, 2019. 

- [3] Z. Khan, A. H. Shah, R. Gul, A. Majid, U. Khan and H. Ahmad, "Morpho-agronomic characterization of cucumber germplasm for yield and yield associated traits," _International Journal of Agronomy and Agricultural Research_ , vol. 6, no. 1, pp. 1-6, 2015. 

- [4] R. Szeliski, “Computer vision: algorithms and applications,” _Springer Science & Business Media_ , 2010. 

- [5] B. Zhou, J. Xu, J. Zhao, A. Li and Q. Xia, "Research on cucumber downy mildew detection system based on SVM classification algorithm," In _3rd international conference on material, mechanical and manufacturing engineering (IC3ME 2015)_ , 2015, doi: 10.2991/ic3me-15.2015.324. 

- [6] D. Pixia and W. Xiangdong. "Recognition of greenhouse cucumber disease based on image processing technology," _Open Journal of Applied Sciences_ , vol. 3, no. 01, pp. 27-31, 2013, doi: 10.4236/ojapps.2013.31B006. 

- [7] Y. Tian and L. Zhang, "Study on the methods of detecting cucumber downy mildew using hyperspectral imaging technology," _Physics Procedia_ , vol. 33, pp 743-750, doi: 10.1016/j.phpro.2012.05.130. 

- [8] P. Pawar, V. Turkar and P. Patil, "Cucumber disease detection using artificial neural network," _2016 International Conference on Inventive Computation Technologies (ICICT)_ , 2016, pp. 1-5, doi: 10.1109/INVENTIVE.2016.7830151. 

Bulletin of Electr Eng & Inf, Vol. 10, No. 6, December 2021 :  3432 – 3443 

ISSN: 2302-9285  3443 

Bulletin of Electr Eng & Inf 

- [9] T. Youwen, L. Tianlai and N. Yan, "The Recognition of Cucumber Disease Based on Image Processing and Support Vector Machine," _2008 Congress on Image and Signal Processing_ , 2008, pp. 262-267, doi: 10.1109/CISP.2008.29. 

- [10] M. A. Khan, T. Akram, M. Sharif, K. Javed, M. Raza and T. Saba, "An automated system for cucumber leaf diseased spot detection and classification using improved saliency method and deep features selection," _Multimedia Tools and Applications_ , vol 79, no. 25, pp. 18627-18656, 2020, doi: 10.1007/s11042-020-08726-8. 

- [11] S. Zhang, X. Wu, Z. You and L. Zhang, "Leaf image based cucumber disease recognition using sparse representation classification," _Computers and electronics in agriculture_ , vol. 134, pp. 135-141,2017, doi: 10.1016/j.compag.2017.01.014. 

- [12] S. Zhang, Y. Zhu, Z. You and X. Wu, "Fusion of superpixel, expectation maximization and PHOG for recognizing cucumber diseases," _Computers and Electronics in Agriculture_ , vol. 140, pp. 338-347, 2017, doi: 10.1016/j.compag.2017.06.016. 

- [13] J. Ma, K. Du, F. Zheng, L. Zhang, Z. Gong and Z. Sun, "A recognition method for cucumber diseases using leaf symptom images based on deep convolutional neural network," _Computers and electronics in agriculture_ , vol. 154, pp. 18-24, 2018, doi: 10.1016/j.compag.2018.08.048. 

- [14] S. Zhang and Z. Wang, "Cucumber disease recognition based on Global-Local Singular value decomposition," _Neurocomputing_ , vol. 205, pp. 341-348, doi: 10.1016/j.neucom.2016.04.034. 

- [15] S. Zhang, S. Zhang, C. Zhang, X. Wang and Y. Shi, "Cucumber leaf disease identification with global pooling dilated convolutional neural network," _Computers and Electronics in Agriculture_ , vol. 162, pp. 422-430. 

- [16] P. Zhang, L. Yang and D. Li, "EfficientNet-B4-Ranger: A novel method for greenhouse cucumber disease recognition under natural complex environment," _Computers and Electronics in Agriculture_ , vol. 176, p. 105652, 2020, doi: 10.1016/j.compag.2020.105652. 

- [17] R. Shankar, S. Harsha and R. Bhandary, "A practical guide to identification and control of cucumber diseases," _Tropica seeds pvt. Ltd_ , vol. 54, 2014. 

- [18] K. G. Liakos, P. Busato, D. Moshou, S. Pearson and D. Bochtis, "Machine learning in agriculture: A review," _Sensors_ , vol. 18, no. 8, p. 2674, 2018, doi: 10.3390/s18082674. 

- [19] Y. Alginahi, “Preprocessing Techniques in Character Recognition,” Character Recognition, _Minoru Mori (Ed.)_ , 2010. 

- [20] M. R. Mia, M. J. Mia, A. Majumder, S. Supriya and M. T. Habib, “Computer vision based local fruit recognition,” _International Journal of Engineering and Advanced Technology (IJEAT)_ , vol. 9, no. 1, pp. 2810-2820, 2019, doi: 10.35940/ijeat.A9789.109119. 

- [21] M. T. Habib, M. J. Mia, M. S. Uddin and F. Ahmed, "An in-depth exploration of automated jackfruit disease recognition," _Journal of King Saud University-Computer and Information Sciences_ , 2020, doi: 10.1016/j.jksuci.2020.04.018. 

- [22] “Color Conversion Algorithms,” [Online]. Available: http://cs.haifa.ac.il/hagit/courses/ist/Lectures/Demos/ColorApplet2/t_convert.html#RGB%20to%20XYZ%20&%2 0XYZ%20to%20RGB [Last accessed on October 18, 2020] 

- [23] A. Majumder, A. Rajbongshi, M. M. Rahman, A. A. Biswas, "Local Freshwater Fish Recognition Using Different CNN Architectures with Transfer Learning," _International Journal on Advanced Science, Engineering and Information Technology_ , vol. 11, no. 3, pp. 1078-1083, 2021, doi: 10.18517/ijaseit.11.3.14134. 

- [24] M. M. Rahman, A. A. Biswas, A. Rajbongshi and A. Majumder, "Recognition of local birds of Bangladesh using MobileNet and Inception-v3," _International Journal of Advanced Computer Science and Applications_ , vol. 11, no. 8, pp. 309-316, 2020, doi: 10.14569/IJACSA.2020.0110840. 

- [25] A. A. Biswas, M. M. Rahman, A. Rajbongshi and A. Majumder, "Recognition of Local Birds using Different CNN Architectures with Transfer Learning," _2021 International Conference on Computer Communication and Informatics (ICCCI)_ , 2021, pp. 1-6, doi: 10.1109/ICCCI50826.2021.9402686. 

- [26] S. K. Maria, S. S. Taki., M. J. Mia, A. A. Biswas., A. Majumder, F. Hasan, “Cauliflower Disease Recognition Using Machine Learning and Transfer Learning,” _Innovations in Computing. Smart Innovation, Systems and Technologies_ , vol 235, pp. 359-375, 2021, doi: 10.1007/978-981-16-2877-1_33. 

- [27] M. T. Habib, M. R. Mia, M. J. Mia, M. S. Uddin and F. Ahmed, "A Computer Vision Approach for Jackfruit Disease Recognition," in _Proceedings of International Joint Conference on Computational Intelligence_ , Springer, Singapore, 2020. pp. 343-353, doi: 10.1007/978-981-15-3607-6_28. 

_Cucumber disease recognition using machine learning and transfer learning (Md. Jueal Mia)_ 

