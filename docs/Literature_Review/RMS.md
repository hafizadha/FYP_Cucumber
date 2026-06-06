www.nature.com/scientificreports 

## **OPEN Accuracy of vascular tortuosity measures using computational modelling** 

**Vishesh Kashyap[1,6] , Ramtin Gharleghi[2,6]**[*] **, Darson D. Li[2] , Lucy McGrath‑Cadell[3] , Robert M. Graham[3] , Chris Ellis[4] , Mark Webster[5] & Susann Beier[2]** 

**Severe coronary tortuosity has previously been linked to low shear stresses at the luminal surface, yet this relationship is not fully understood. Several previous studies considered different tortuosity metrics when exploring its impact of on the wall shear stress (WSS), which has likely contributed to the ambiguous findings in the literature. Here, we aim to analyze different tortuosity metrics to determine a benchmark for the highest correlating metric with low time‑averaged WSS (TAWSS). Using Computed Tomography Coronary Angiogram (CTCA) data from 127 patients without coronary artery disease, we applied all previously used tortuosity metrics to the left main coronary artery bifurcation, and to its left anterior descending and left circumflex branches, before modelling their TAWSS using computational fluid dynamics (CFD). The tortuosity measures included tortuosity index, average absolute‑curvature, root‑mean‑squared (RMS) curvature, and average squared‑derivative‑ curvature. Each tortuosity measure was then correlated with the percentage of vessel area that showed a < 0.4 Pa TAWSS, a threshold associated with altered endothelial cell cytoarchitecture and potentially higher disease risk. Our results showed a stronger correlation between curvature‑based versus non‑curvature‑based tortuosity measures and low TAWSS, with the average‑absolute‑ curvature showing the highest coefficient of determination across all left main branches (** _**p**_ **< 0.001), followed by the average‑squared‑derivative‑curvature (** _**p**_ **= 0.001), and RMS‑curvature (** _**p**_ **= 0.002). The tortuosity index, the most widely used measure in literature, showed no significant correlation to low TAWSS (** _**p**_ **= 0.86). We thus recommend the use of average‑absolute‑curvature as a tortuosity measure for future studies.** 

**Abbreviations** CFD Computational fluid dynamics CTCA Computed tomography coronary angiography LMCA Left main coronary artery LAD Left anterior descending artery LCx Left circumflex artery RMS Root-mean-squared SCAD Spontaneous coronary artery dissection TAWSS Time average wall shear stress d Vessel diameter q Volumetric flow rate τ Tortuosity index κa Average-absolute-curvature κr RMS-curvature κd Average-squared-derivative-curvature 

> 1Mechanical and Aerospace Engineering Department, Henry Samueli School of Engineering and Applied Science, University of California, Los Angeles, USA.[2] School of Mechanical and Manufacturing Engineering, University of New South Wales, Sydney, NSW, Australia.[3] Molecular Cardiology and Biophysics Division, Victor Chang Cardiac Research Institute, Sydney, NSW, Australia.[4] Auckland Heart Group, Auckland, New Zealand.[5] Auckland City Hospital, Auckland, New Zealand.[ 6] These authors contributed equally: Vishesh Kashyap and Ramtin Gharleghi.[*] email: r.gharleghi@student.unsw.edu.au 

**Scientific Reports** |          (2022) 12:865 | https://doi.org/10.1038/s41598-022-04796-w Content courtesy of Springer Nature, terms of use apply. Rights reserved 

1 

www.nature.com/scientificreports/ 

Mild coronary tortuosity, marked by larger vascular bending angles, is common and can even be found in people lacking coronary artery  disease[1][,][2] . Strong tortuosity is a clinical anomaly, however, and defined by tight vessel curvature or  bending[3] . Increased coronary tortuosity has been reported in patients suffering from spontaneous coronary artery dissection (SCAD)[4] , a condition with a high prevalence in females, and a global scoring system based on the number and angle of curves in the coronary arteries has been proposed for the use in evaluating tortuosity in these  patients[4] . Increased coronary and other vascular tortuosity is also more common in the  elderly[5] , and those with  hypertension[6] . Tortuosity has also been associated with inherited arteriopathies, such as LoeysDietz Syndrome and Marfan  Syndrome[5] . It is hypothesized that the mechanism linking severe coronary tortuosity to adverse clinical outcomes is that tortuosity-induced blood flow alterations result in non-physiological, adverse shear stress at the luminal vessel  wall[7][,][8] . However, coronary tortuosity has been reported to be more common in women albeit, paradoxically, women have less severe coronary artery disease than  men[9] . Together, the clinical relevance of tortuosity has yield inconsistent and contradictory  results[10][–][12] . 

Several studies have aimed to understand the link between blood flow and tortuosity in coronary arteries, whereby two different tortuosity metrics have been predominantly used: (i) the tortuosity  index[2][,][3][,][13][,][14] , defined as the ratio between the length of a vessel segment and the distance between its start and endpoint, and (ii) the absolute-curvature  measure[2][,][3][,][13][,][15][–][20] . These were studied in both  idealized[3][,][14][,][15] and patient-specific computational models[2][,][13][,][14][,][16] , and experimental work was also undertaken for  idealized[18][,][19] and patient-specific  coronaries[20] . Much of the available literature is focused on factors affecting Wall Shear Stress (WSS)[21] or equivalently Endothelial Shear Stress (ESS). Low WSS values have been associated with higher disease risk, whereby in vivo studies in  rabbit[22] and  swine[23] have shown close association between areas of low WSS and endothelial cell proliferation leading to neointimal hyperplasia. Computational studies, which have used idealized  models[3][,][24] , have reported that increased vessel tortuosity adversely effects flow resulting in higher flow helicity and overall lower WSS. 

Patient-specific geometric considerations were found to dampen this effect  overall[3] , which is likely due to small local changes in curvature on the arterial surface. For patient-specific studies, there appears to be a general disagreement between the specific effects of tortuosity on haemodynamics in the separate branch segments of the left main coronary. Specifically, when using the tortuosity index as a measure, there was a strong correlation between tortuosity and larger areas of low shear stress only in the left main coronary artery (LMCA) and left arterial descending (LAD)  artery[2][,][16] . For tortuosity in the left circumflex (LCx) artery, one study showed a weak correlation[2] with low Time Averaged WSS (TAWSS) whereas another showed a strong negative  correlation[16] . Contrary to both these findings, another study found that the wall shear stress in LMCA decreased overall with tortuosity[3] . When absolute-curvature was used as the tortuosity measure, no correlation was found between vessel shape and  TAWSS[2] , yet others reported a strong negative correlation between LCx artery curvature and TAWSS[16] . 

It becomes apparent that there remains a lack of understanding of the effect of tortuosity and how to best measure its clinical impact. Tortuosity index is the most commonly used tortuosity metric due to its ease of calculation and clinical applicability, and thus is the most widely published measure in this context. However, Fig. 1 shows an example where the reliance on the tortuosity index can lead to aberrant results. In fact, following the mathematical definition of tortuosity in 3D  space[25] described as 3D curves, the definition of tortuosity index does not account for actual tortuosity in 3D space. However, the tortuosity index has been deemed a useful metric in clinical practice and research due to its ease of calculation and clinical applicability with 2D medical imaging, given that many important coronary imaging modalities (invasive CA and CTCA) utilize 2D representations of 3D structures. As a result, it is commonly considered as a clinically relevant measure and has been widely published as a measure for arterial tortuosity. 

The main aim of this study is therefore to explore major tortuosity measures and their ability to predict low TAWSS (< 0.4 Pa) values that are non-physiological. To do so we consider the largest number of patient-specific left main coronary geometries to date (n = 127, n = 8 being the largest number considered  previously[2][,][13] ), but also include tortuosity measures which are commonly used in other vessels. Specifically, we analyzed (i) the tortuosity index commonly used in the  carotid[26] ,  retinal[17] ,  cerebral[27] and abdominal  arteries[28] , (ii) the absolute-curvature used in  carotid[29] ,  femoral[30] and retinal  vessels[31][–][33] , (iii) the squared-curvature used in retinal  vessels[33][,][34] , and (iv) the square-derivative-curvature[35] . With this study design, we aim to make a meaningful recommendation for a tortuosity measure most suited for analysis of hemodynamics, and one that has important clinical implications. 

## **Methods** 

**Left main coronary artery geometries.** We previously published on the process of data and image acquisition[36] . Briefly, coronary artery bifurcations were reconstructed from 127 (CTCA) images collected after obtaining written, informed consent with approval by the University of Auckland (Ref. 022,961) and UNSW Human Research Ethics Committees (Ref. HC190145). The research was conducted in accordance with the Declaration of Helsinki and the Australian National Statement on Ethical Conduct in Human Research. The patients had coronary artery disease symptoms and thus underwent a CTCA but showed no obstruction and had a zero-calcium score. For virtual reconstruction, the images were segmented using OsiriX 4.1.2 with the CMIV CTA plugin and the surface meshes were generated using MiaLite. Surface smoothing was carried out using the open-source Vascular Modelling Toolkit (version 1.4.0, VMTK) using Taubin’s  Smoothing[37] with a passband frequency of 0.03 and 30 iterations. An unstructured tetrahedral volumetric mesh was then created for computational analysis, which included entrance and exit extensions of four times the vessel radius. The mesh size and time-step were selected based on a sensitivity study, with < 1% change in TAWSS when doubling mesh density or halving timestep size (see supplementary material for details). A radius adaptive meshing method was used, that generates denser meshes in narrower regions, hence long or narrow vessels would have the highest num- 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w Content courtesy of Springer Nature, terms of use apply. Rights reserved 

2 

www.nature.com/scientificreports/ 

**Figure 1.** The behavior of mean curvature is more consistent and intuitive than the tortuosity index, in both 2- and 3-dimensional cases (left to right). Among the two lines shown, the one with an extra curved segment (red) has a greater mean curvature, but a significantly lower value of tortuosity index compared to the line with only a single bend (blue). This highlights an inherent issue with metrics such as tortuosity index, which do not consider the entire geometry. 

**Figure 2.** Computational dynamic mesh generated, with the vessel centerline shown in red. 

ber of elements. The average number of elements was 1.85 ×  10[6] ± 0.25 ×  10[6] (mean ± std. dev.) with an average density of 5790 ± 4373 elements/mm[3] (std. dev. 4373). Five boundary layers were used to allow near wall values to be resolved accurately. Figure 2 shows an example mesh generated and the vessel centerline. The Vascular Modelling Toolkit (VMTK)[38] was used to calculate and smooth the centerlines based on the surface mesh. Each branch of the bifurcation was sliced after a length of 10 mm from the bifurcation point. The centerlines were then resampled with equal spacing of 0.01 mm to minimize errors that would be introduced based on discretization. 

**Tortuosity metrics.** Major measures of tortuosity are 3-dimensional and include the tortuosity index, average absolute-curvature, RMS curvature, and average squared-derivative-curvature, which are explained in detail, as follows, and in Table 1 and Fig. 3. 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w nature portfolio Content courtesy of Springer Nature, terms of use apply. Rights reserved 

3 

www.nature.com/scientificreports/ 

**==> picture [354 x 108] intentionally omitted <==**

**----- Start of picture text -----**<br>
Measure Symbol Formula Previous work which used these tortuosity measures<br>Tortuosity index τ CL 1,2,30<br>se Total absolute-curvature* κ ta tt 21 [κ][(] [t] [)] [dt] 31,39,40<br>e Total squared-curvature* κ tr tt 21 [κ] [2][(] [t] [)] s [dt] 31,41<br>Average absolute-curvature κ a tt 21 [κ][(] [t] [)] [dt] 31<br>ee L<br>RMS-curvature κ r tt 21 [κ] L [2][(] [t] [)] [dt] 31<br>Average squared-derivative-curvature κ d tt 21 [(] [d] [κ] dt [(] [t] [)] )2 dt 35<br>ee L<br>**----- End of picture text -----**<br>


**Table 1.** Overview of tortuosity measures. _L_ = _length of vessel, C_ = _length of chord between vessel ends,_ κ = _curvature._ *The total absolute-curvature and the total squared curvature are not considered in this study, since these metrics are not scale invariant and dependent on the arc length of the vessels. 

**Figure 3.** Sample representation of analyzed tortuosity metrics. Top left, the tortuosity index is the ratio of the length of the centerline (L) to the chord between its ends (C). The metrics used to calculate tortuosity index represented here through the centerline of the vessels because of curvature measures. The absolute-curvature is the normalized mean of the curvature moduli over the centerline, while the RMS curvature penalizes larger values of curvature. The average squared-derivative-curvature rises when there is a sudden change in curvature. 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w nature portfolio Content courtesy of Springer Nature, terms of use apply. Rights reserved 

4 

www.nature.com/scientificreports/ 

|**Metric**||**LMCA**|**LMCA**|**LAD**|**LAD**|**LCx**|**LCx**|
|---|---|---|---|---|---|---|---|
|||**x**|**± SD**|**x**|**± SD**|**x**|**± SD**|
|Tortuosity index|τ|1.01|0.01|1.02|0.03|1.03|0.03|
|Average absolute-curvature|κa|0.40|0.11|0.51|0.10|0.50|0.08|
|RMS-curvature|κr|0.67|0.17|0.76|0.14|0.74|0.11|
|Average squared-derivative curvature|κd|0.06|0.03|0.08|0.03|0.07|0.02|



**Table 2.** Mean (x) and SD values of tortuosity metrics studied in 127 left main bifurcations. 

- **Tortuosity Index:** The most commonly used tortuosity measure, which is the ratio of the length of a vessel segment to the distance between its start and  endpoint[1][,][2] **.** 

- **Average Absolute-Curvature and RMS-Curvature:** Curvature, as considered here, is the reciprocal of the radius of curvature at a particular point on the centerline of the vessel. The Average Absolute-Curvature and RMS Curvature represent the absolute average and the root mean square over the physical length of the vessel respectively[31][,][34] . 

- **Average Squared-Derivative-Curvature:** Equal to the integral of the square of the derivative of the curvature, averaged over vessel length; described by Patasius et al.[35] as another curvature-based tortuosity measure. 

The described tortuosity metrics were calculated separately for the LMCA, LAD and LCx vessels, yielding a total of 12 values (4 metrics × 3 branches) for every patient (× 127) forming a total of 1524 considerations. 

**Computational modelling.** A parabolic flow profile was prescribed at the inlet and constant pressure of 0 atm at the  outlet[24] . The constant pressure outlet has also been a common assumption in published  literature[42][,][43] and is generally accepted for healthy vessels since realistic outlet conditions are often not available, and because of previous published validation with in vitro  data[44] . The velocity–time profile and flow rate were adapted from previous  studies[45] , and the flow was scaled according to equation developed by Giessen et al. ( q = 1.43d[1.55] )[46] using the inlet  radii[47] . The Carreau–Yasuda  model[48] was used to simulate blood rheology. The walls of the artery were assumed to be rigid, in line with a previous study demonstrating that the modeling fluid–structure interaction led to less than 2% changes in  TAWSS[49] . These boundary conditions follow the recommendations based on the published  recommendations[50] for cardiovascular studies. The CFD analyses were conducted using ANSYS CFX (version 18.2) on a high-performance computing cluster (Katana, University of New South Wales) using 16 core Intel Xeon CPUs and 32 GB RAM. Each simulation took an average of 2 h and involved an initial steady-state simulation followed by a transient simulation spanning four cardiac cycles. Results were obtained from the fourth cycle to minimize transient start-up effects. The High Resolution Scheme is used to discretize the advection terms of the Navier Stokes equations, and the Second Order Backward Euler scheme is used to discretize the transient terms. The CFL number was below  5[51] and raw residuals of the governing equations are normalized[52] to satisfy a convergence criterion of  10[−4] for all variables. The average Reynolds Number was below 120, and a laminar fluid model was applied. 

**Statistical analysis.** The result parameter for the 127 patient-specific bifurcations was the normalized vessel area exposed to the commonly used threshold of TAWSS < 0.4 Pa, which is considered as non-physiologically low[53] . Only the original bifurcation region, without the flow extensions, was considered for the area calculation. A multivariate linear regression analysis was conducted to assess the performance of each tortuosity metric in explaining low shear stress. Models with the highest coefficient of determination (adjusted for number of predictors, i.e. adjusted  R[2] ) were deemed to be superior in predicting low shear stress prevalence, as they explain a larger portion of the shear stress variation. The obtained values of _p_ -value were divided into three groups, indicating a significance level of 0.05 (*), 0.01 (**) and 0.001 (***). 

## **Results** 

**Tortuosity values.** Table 2 shows the mean and standard deviation of the tortuosity measures tested. As these measures have a very different mean and standard deviation, it would be prudent to first normalize the distributions to the same mean and standard deviation. Figure 4 shows the normalized distribution of the tortuosity metrics. Table 3 shows statistical measures of the distribution’s shape measuring kurtosis, how thick the distribution’s tails are compared to a normal distribution, which has a kurtosis of 0, and skewness, with zero skewness indicating a symmetrical distribution and positive skewness indicating right-skewed distribution. The tortuosity index shows large deviations from a normal distribution with large values of skewness and kurtosis. Average curvature, while still not statistically normally distributed, is generally the closest tortuosity metric to a normal distribution. This would reduce the spurious effects on common statistical methods with the assumption of the data being normally distributed. 

**Correlation to low TAWSS.** 

**Correlation to low TAWSS.** Results for all measures are summarized in Table 4, reporting  R[2] and _p_ -values for all left main segments in all 127 cases. The absolute-curvature showed a significant correlation to the percentage vessel area coverage of low TAWSS in the LMCA and LAD segments, and a similar trend for the LCx. For both RMS curvature and average squared-derivative-curvature, a significant correlation is observed for the 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w Content courtesy of Springer Nature, terms of use apply. Rights reserved 

5 

www.nature.com/scientificreports/ 

**Figure 4.** Normalized distribution of tortuosity metrics (n = 127). 

|**Metric**|**LMCA**|**LMCA**|**LAD**|**LAD**|**LCX**|**LCX**|**Whole**<br>**bifurcation**|**Whole**<br>**bifurcation**|
|---|---|---|---|---|---|---|---|---|
||**Kurtosis**|**Skew**|**Kurtosis**|**Skew**|**Kurtosis**|**Skew**|**Kurtosis**|**Skew**|
|Tortuosity index|10.13|2.71|8.06|2.53|10.18|2.9|9.46|2.71|
|Average-curvature|2.38|1.12|1.43|1.02|0.64|0.91|1.49|1.02|
|RMS-curvature|20.65|3.76|1.99|1.21|0.21|0.67|7.62|1.88|
|Average squared-derivative-curvature|63.25|7.68|1.52|1.29|0.51|1.0|21.76|3.32|



**Table 3.** Kurtosis and skewness of tortuosity metrics studied in 127 left main bifurcations and LAD and LCx branches. 

||**LMCA**|**LMCA**|**LAD**|**LAD**|**LCx**|**LCx**|**Complete**<br>**bifurcation**|**Complete**<br>**bifurcation**|
|---|---|---|---|---|---|---|---|---|
||**R2**|**_p_-value**|**R2**|**_p_-value**|**R2**|**_p_-value**|**R2**|**_p_-value**|
|Tortuosity index|− 0.011|0.660|0.026|0.099|0.007|0.276|− 0.018|0.865|
|Average absolute-curvature|0.196|< 0.001***|0.232|< 0.001***|0.061|0.013*|0.112|0.001***|
|RMS-curvature|0.113|< 0.001***|0.164|< 0.001***|0.010|0.236|0.093|0.002**|
|Average squared-derivative-curvature|0.086|0.003**|0.160|< 0.001***|0.007|0.274|0.101|0.001***|



**Table 4.** Tortuosity metrics statistical correlation to the low TAWSS < 0.4 Pa normalized vessel area coverage. Higher  R[2] indicates better performance, i.e. the predictors account for a larger proportion of the variance observed in TAWSS. Note that  R[2] has been adjusted for multiple predictors and hence may be negative particularly for underperforming models. * _p_ ≤ 0.05;  ** _p_ ≤ 0.01; *** _p_ ≤ 0.001. 

LMCA and LAD, yet there is no trend for the LCx segment. Interestingly, for the commonly used tortuosity index, no correlation is observed overall ( _p_ > 0.05). For the LCx branch, the only correlation is observed for the absolute-curvature, ( _p_ < 0.05), making this the only metric with a statistically significant correlation between low TAWSS and LCx value. A sample low TAWSS contour is shown in Fig. 5. It can be seen that vessels with higher curvature result in areas of low TAWSS on the outer wall of the curve. 

## **Discussion** 

The current work utilized a statistical analysis of CFD results from the evaluation of 127 patient-specific left main coronary bifurcations, to determine which among four tortuosity metrics—tortuosity index, average absolutecurvature, RMS-curvature, or average squared-derivative-curvature—would better explain variations in TAWSS. 

First, we demonstrated that curvature-based metrics consistently perform better than the tortuosity index— the most widely used metric in literature, explaining a significantly larger proportion of the variation in shear stress between patients. Curvature based metrics accounted for 6–27% of TAWSS variance, with an average of 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w nature portfolio Content courtesy of Springer Nature, terms of use apply. Rights reserved 

6 

www.nature.com/scientificreports/ 

**Figure 5.** Example of low Time Average Wall Shear Stress (TAWSS) contour. 

10% for the whole bifurcation, compared to the tortuosity index, which could not explain any amount of TAWSS variance. Second, the tortuosity metrics show different distributions, with the average curvature metric closest to a normal distribution and the tortuosity index being the most dissimilar to normal distribution. Moreover, we did not find a significant relationship between the tortuosity index and low TAWSS. However, a significant positive relationship was discovered between curvature-based indices and low TAWSS area coverage. 

Curvature-based metrics are based on the change of the vessel centerline trajectory from a straight path. These variations will require changes in blood flow direction and can have a notable impact on TAWSS. Compared to average absolute-curvature, RMS-curvature additionally accentuates sharp turns and average squared-derivativecurvature accentuates segments with rapidly changing curvature. Our results showed average absolute-curvature performing better than others, indicating the additional complexity accounted for by the other two metrics did not play a significant role. 

Nevertheless, in clinical context, with coronary angiograms considered the ‘gold standard’ when assessing coronary artery pathology, only 2D representations of 3D coronary vessels are imaged. In CTCA studies, much of the vessel analysis is also performed on raw 2D images, because 3D reconstructions are considered more prone to error magnification. Therefore, the tortuosity index is currently of great popularity in the clinical setting. However, based on our findings, the average curvature-based metrics appears to be markedly superior to the tortuosity index in predicting the occurrence of a low TAWSS in coronary arteries. 

Previous studies that have used tortuosity index to correlate shear stress in coronary  arteries[2][,][13] have obtained higher averages and wider spreads of TAWSS in comparison to our reported values here. However, these studies are not directly comparable as they measured tortuosity beyond the LMCA segment where tortuosity characteristics may change. Moreover, a large range of methodologies has previously been used within literature which hinders a clear comparison of results. For example, previous studies have calculated curvature immediately at the bifurcation  point[13] rather than for the whole vessel segment, combined LMCA-LAD and LMCA-LCX branches rather than considering them  separately[2] , modeled a steady-state fluid flow instead of accounting for the transient cardiac  cycle[2] , or used the total curvature metric instead of the  average[2][,][13] , which is not scale-invariant and would be affected by the length of the vessels. Small sample sizes in previous literature (maximum of 8 patient  cases[2][,][13] ) may also contribute to disagreement in comparison to our 127 patient cases. To our knowledge, no other study has utilized RMS-curvature or average squared-derivative-curvature for coronary arteries before, yet these have been found relevant for retinal  vasculature[31][,][35] . 

A limitation of this work is that other coronary shape characteristics, such as the vessel diameter profile, may . also affect the hemodynamic correlation predicted and may even have interdependent effects with  tortuosity[54] However, as this is a comparative analysis, it should be interpreted not as an attempt to predict TAWSS solely from tortuosity since other arterial geometric characteristics likely have an interdependent  effect[55] , and thus it is sensible that the  R[2] values obtained are low. Rather, this work presents a comparison between different tortuosity metrics in a large coronary artery cohort. Near-wall effects and the surface roughness of arterial walls . after reconstruction may also impact the quantitative values of hemodynamic computed in a similar  manner[56] Additionally, a constant pressure outlet condition is used due to the unavailability of patient-specific data, which may result in different behavior compared to in-vivo blood flow. Finally, this work only considers the left main bifurcation, and the results may not be applicable to downstream vessels. 

Overall, previous investigators used different tortuosity metrics that make uniform interpretations of results across studies difficult. Here, we showcased the variations in the correlations with TAWSS as a result of these 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w nature portfolio Content courtesy of Springer Nature, terms of use apply. Rights reserved 

7 

www.nature.com/scientificreports/ 

metrics, highlighting the need for a predictive tortuosity metric. We demonstrated that curvature-based metrics perform better than the commonly used tortuosity index when correlating to coronary bifurcation hemodynamics, possibly since they account for small-scale anatomical variations within the vessel and are independent of the vessel distance considered. 

With the tortuosity index not accurately capturing a “global” metric of a curve, this result is overall not surprising. However, its prominence to date in research is largely derived from the ease of use and applicability to common 2D imaging in the clinical context. Still, we hope to herewith increase the understanding of such assessment to advocate its significant shortcomings for meaningful results, which may have mitigated coherency in interpretation of relevant clinical observations to date. Hence, we propose that the average absolute-curvature is a more appropriate metric for coronary tortuosity considerations rather than the commonly used tortuosity index and should therefore be used as a new benchmark measure in future research. Clinically, this may help to better link coronary artery anatomical anomalies to adverse clinical events such as SCAD. 

## **Data availability** 

The datasets generated and analyzed during the current study are available from the corresponding author on reasonable request. 

Received: 26 May 2021; Accepted: 17 December 2021 

## **References** 

1. Han, H. Twisted blood vessels: Symptoms, etiology and biomechanical mechanisms. _J. Vasc. Res._ **49** , 185–187 (2012). 

2. Malvè, M. _et al._ Tortuosity of coronary bifurcation as a potential local risk factor for atherosclerosis: CFD steady state study based on in vivo dynamic CT measurements. _Ann. Biomed. Eng._ **43** (1), 82–93 (2015). 

3. Vorobtsova, N. _et al._ Effects of vessel tortuosity on coronary hemodynamics: An idealized and patient-specific computational study. _Ann. Biomed. Eng._ **44** (7), 2228–2239 (2016). 

4. Eleid, M. _et al._ Coronary artery tortuosity in spontaneous coronary artery dissection: Angiographic characteristics and clinical implications. _Circ. Cardiovasc. Interven._ **7** (5), 656–662 (2014). 

5. Ciurică, S. _et al._ Arterial tortuosity: Novel implications for an old phenotype. _Hypertension_ **73** (5), 951–960 (2019). 

6. Hiroki, M., Miyashita, K. & Oda, M. Tortuosity of the white matter medullary arterioles is related to the severity of hypertension. _Cerebrovasc. Dis._ **13** , 242–250 (2002). 

7. Buradi, A. & Mahalingam, A. Impact of coronary tortuosity on the artery hemodynamics. _Biocybern. Biomed. Eng._ **40** (1), 126–147 (2020). 

8. Caro, C., Fitz-Gerald, J. & Schroter, R. Atheroma and arterial wall shear-observation, correlation and proposal of a shear dependent mass transfer mechanism for atherogenesis. _Proc. R. Soc. Lond. Ser. B Biol. Sci._ **177** (1046), 109–133 (1971). 

9. Chiha, J. _et al._ Gender differences in the prevalence of coronary artery tortuosity and its association with coronary artery disease. _IJC Heart Vasc._ **14** , 23–27 (2017). 

10. Kahe, F. _et al._ Coronary artery tortuosity: A narrative review. _Coron. Artery Dis._ **31** (2), 187–192 (2020). 

11. Li, Y. _et al._ Clinical implication of coronary tortuosity in patients with coronary artery disease. _PLoS ONE_ **6** (8), e24232 (2011). 12. Khosravani-Rudpishi, M., Joharimoghadam, A. & Rayzan, E. The significant coronary tortuosity and atherosclerotic coronary artery disease; What is the relation?. _J. Cardiovasc. Thorac. Res._ **10** (4), 209–213 (2018). 

13. Pinho, N. _et al._ Correlation between geometric parameters of the left coronary artery and hemodynamic descriptors of atherosclerosis: FSI and statistical study. _Med. Biol. Eng. Comput._ **57** (3), 715–729 (2019). 

14. Weydahl, E. & Moore, J. Dynamic curvature strongly affects wall shear rates in a coronary artery bifurcation model. _J. Biomech._ **34** (9), 1189–1196 (2001). 

15. Liu, G., Wu, J., Ghista, D., Huang, W. & Wong, K. Hemodynamic characterization of transient blood flow in right coronary arteries with varying curvature and side-branch bifurcation angles. _Comput. Biol. Med._ **64** , 117–126 (2015). 

16. Pinho, N. _et al._ The impact of the right coronary artery geometric parameters on hemodynamic performance. _Cardiovasc. Eng. Technol._ **10** (2), 257–270 (2019). 

17. Nafia, T., Handayani, A. & Mengko, T. Evaluation of retinal vascular tortuosity indexes. In _5th International Conference on Instrumentation, Communications, Information Technology, and Biomedical Engineering (ICICI-BME)_ , 111–116 (2017). 

18. Schilt, S., Moore, J. Jr., Delfino, A. & Meister, J. The effects of time-varying curvature on velocity profiles in a model of the coronary arteries. _J. Biomech._ **29** (4), 469–474 (1996). 

19. Kirpalani, A., Park, H., Butany, J., Johnston, K. & Ojha, M. Velocity and wall shear stress patterns in the human right coronary artery. _J. Biomech. Eng._ **121** (4), 370–375 (1999). 

20. Iwami, T. _et al._ Importance of left anterior descending coronary artery curvature in determining cross-sectional plaque distribution assessed by intravascular ultrasound. _Am. J. Cardiol._ **82** (3), 381–384 (1998). 

21. Stone, P. _et al._ Effect of endothelial shear stress on the progression of coronary artery disease, vascular remodeling, and in-stent restenosis in humans: In vivo 6-month follow-up study. _Circulation_ **108** (4), 438–444 (2003). 

22. LaDisa, J. _et al._ Alterations in wall shear stress predict sites of neointimal hyperplasia after stent implantation in rabbit iliac arteries. _Am. J. Physiol.-Heart Circ. Physiol._ **288** , H2465–H2475 (2005). 

23. Morlacchi, S. _et al._ Hemodynamics and in-stent restenosis: Micro-CT images, histology, and computer simulations. _Ann. Biomed. Eng._ **39** , 2615 (2011). 

24. Chaichana, T., Sun, Z. & Jewkes, J. Haemodynamic analysis of the effect of different types of plaques in the left coronary artery. _Comput. Med. Imaging Graph._ **37** (3), 197–206 (2013). 

25. Kreyszig, E. _Differential Geometry_ (Dover Publications Inc, 1991). 

26. Lee, S., Antiga, L., Spence, J. & Steinman, D. Geometry of the carotid bifurcation predicts its exposure to disturbed flow. _Stroke_ **39** (8), 2341–2347 (2008). 

27. Kim, B. _et al._ Vascular tortuosity may be related to intracranial artery atherosclerosis. _Int. J. Stroke_ **10** (7), 1081–1086 (2015). 

28. Lee, J., Jang, L., Sun, W., Park, J. & Choi, J. Relationship between tortuosity and atherosclerotic changes of the abdominal aorta. _Korean J. Vasc. Endovasc. Surg._ **27** (4), 145–150 (2011). 

29. Gallo, D., Steinman, D. & Morbiducci, U. An insight into the mechanistic role of the common carotid artery on the hemodynamics at the carotid bifurcation. _Ann. Biomed. Eng._ **43** (1), 68–81 (2015). 

30. Smedby, O. _et al._ Two-dimensional tortuosity of the superficial femoral artery in early atherosclerosis. _J. Vasc. Res._ **30** (4), 181–191 (1993). 

31. Hart, W., Goldbaum, M., Côté, B., Kube, P. & Nelson, M. Automated measurement of retinal vascular toruosity. In _Proceedings on AMIA Annual Fall Symposium_ (1997). 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w nature portfolio Content courtesy of Springer Nature, terms of use apply. Rights reserved 

8 

www.nature.com/scientificreports/ 

32. Hart, W., Goldbaum, M., Côté, B., Kube, P. & Nelson, M. Measurement and classification of retinal vascular tortuosity. _Int. J. Med. Inform._ **53** , 239–252 (1999). 

33. Nafia, T. & Handayani, A. Quantification of retinal vascular tortuosity: Evaluation on different numbers of sampling points. In _2nd International Conference on Biomedical Engineering (IBIOMED)_ , 39–43 (2018). 

34. Cheung, C. _et al._ Quantitative and qualitative retinal microvascular characteristics and blood pressure. _J. Hypertens._ **29** , 1380–1391 (2011). 

35. Patasius, M., Marozas, V., Lukosevicius, A. & Jegelevicius, D. Evaluation of tortuosity of eye blood vessels using the integral of square of derivative of curvature. In _EMBEC’05: Proceedings on 3rd IFMBE European Medical and Biological Engineering Conference_ , 1589 (2005). 

36. Medrano-Gracia, P. _et al._ A computational atlas of normal coronary artery anatomy. _EuroIntervention_ **12** (7), 845–854 (2016). 

37. Taubin, G. Curve and surface smoothing without shrinkage. In _Proceedings on IEEE international Conference on Computer Vision_ , 852–857 (1995). 

38. Vascular Modeling Toolkit. http:// www. vmtk. org/. Accessed 22 September 2021. 

39. Bhuiyan, A., Nath, B., Ramamohanarao, K., Kawasaki, R. & Wong, T. Automated analysis of retinal vascular tortuosity on color retinal images. _J. Med. Syst._ **36** , 689–697 (2010). 

40. O’Flynn, P., O’Sullivan, G. & Pandit, A. Methods for three-dimensional geometric characterization of the arterial vasculature. _Ann. Biomed. Eng._ **35** (8), 1369–1381 (2007). 

41. Dougherty, G., Johnson, M. & Wiers, M. Measurement of retinal vascular tortuosity and its application to retinal pathologies. _Med. Biol. Eng. Comput._ **48** (1), 87–95 (2010). 

42. Mohammadi, H. & Bahramian, F. Boundary conditions in simulation of stenosed coronary arteries. _Cardiovasc. Eng._ **9** , 83–91 (2009). 

43. Boutsianis, E. _et al._ Computational simulation of intracoronary flow based on real coronary geometry. _Eur. J. Cardio-Thorac. Surg._ **26** (2), 248–256 (2004). 

44. Beier, S. _et al._ Dynamically scaled phantom phase contrast MRI compared to true-scale computational modeling of coronary artery flow. _J. Magn. Reson. Imaging_ **44** (4), 983–992 (2016). 

45. Nichols, W., O’Rourke, M., Vlachopoulos, C., Hoeks, A. & Reneman, R. _The Coronary Circulation in McDonald’s Blood Flow in Arteries: Theoretical, Experimental and Clinical Principles_ 375–396 (Hodder Arnold, 2011). 

46. van der Giessen, A. _et al._ The influence of boundary conditions on wall shear stress distribution in patients specific coronary trees. _J. Biomech._ **44** (6), 1089–1095 (2011). 

47. Formaggia, L., Lamponi, D. & Quarteroni, A. One-dimensional models for blood flow in arteries. _J. Eng. Math._ **47** (3–4), 251–276 (2003). 

48. Johnston, B., Johnston, P., Corney, S. & Kilpatrick, D. Non-Newtonian blood flow in human right coronary arteries: Transient simulations. _J. Biomech._ **39** (6), 1116–1128 (2006). 

49. Chiastra, C., Migliavacca, F., Martinez, M. & Malve, M. On the necessity of modelling fluid–structure interaction for stented coronary arteries. _J. Mech. Behav. Biomed. Mater._ **34** , 217–230 (2014). 

50. Gijsen, F. _et al._ Expert recommendations on the assessment of wall shear stress in human coronary arteries: Existing methodologies, technical considerations, and clinical applications. _Eur. Heart J._ **40** (41), 3421–3433 (2019). 

51. Norris, S. _A Parallel Navier Stokes Solver for Natural Convection and Free Surface Flow_ (The University of Sydney, 2000). 

52. Ansys, I. _ANSYS CFX-Solver Theory Guide_ (Canonsburg, 2021). 

53. Malek, A., Alper, S. & Izumo, S. Hemodynamic shear stress and its role in atherosclerosis. _JAMA_ **282** , 2035–2042 (1999). 

54. Beier, S. _et al. Vascular Hemodynamics with Computational Modeling and Experimental Studies. Computing and Visualization for Intravascular Imaging and Computer-Assisted Stenting_ 1st edn, 227–252 (Elsevier, 2017). 

55. Beier, S. _et al._ Impact of bifurcation angle and other anatomical characteristics on blood flow—A computational study of nonstented and stented coronary arteries. _J. Biomech._ **49** (9), 1570–1582 (2016). 

56. Owen, D., Schenkel, T., Shepherd, D. & Espino, D. Assessment of surface roughness and blood rheology on local coronary haemo- 

   - dynamics: A multi-scale computational fluid dynamics study. _J. R. Soc. Interface_ **17** (169), 20200327 (2020). 

## **Acknowledgements** 

This research was undertaken with the assistance of resources and services from the National Computational Infrastructure (NCI), which is supported by the Australian Government. 

## **Author contributions** 

V.K. and R.G. designed and performed the hemodynamic simulations and analyzed the results with assistance from D.D.L., M.W. and S.B. C.E. assisted with the initial data collection, and R.M.G. and L.M.C. assisted with the clinical interpretation and context of the work. All authors contributed to the preparation of this manuscript. 

## **Funding** 

This work was supported by the Auckland Academic Health Alliance (AAHA) and the Auckland Medical Research Foundation (AMRF). RMG is supported by a NSW Government Senior Clinician Grant. 

## **Competing interests** 

The authors declare no competing interests. 

## **Additional information** 

**Supplementary Information** The online version contains supplementary material available at https:// doi. org/ 10. 1038/ s41598- 022- 04796-w. 

**Correspondence** and requests for materials should be addressed to R.G. 

**Reprints and permissions information** is available at www.nature.com/reprints. 

**Publisher’s note** Springer Nature remains neutral with regard to jurisdictional claims in published maps and institutional affiliations. 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w Content courtesy of Springer Nature, terms of use apply. Rights reserved 

9 

www.nature.com/scientificreports/ 

**Open Access** This article is licensed under a Creative Commons Attribution 4.0 International License, which permits use, sharing, adaptation, distribution and reproduction in any medium or format, as long as you give appropriate credit to the original author(s) and the source, provide a link to the Creative Commons licence, and indicate if changes were made. The images or other third party material in this article are included in the article’s Creative Commons licence, unless indicated otherwise in a credit line to the material. If material is not included in the article’s Creative Commons licence and your intended use is not permitted by statutory regulation or exceeds the permitted use, you will need to obtain permission directly from the copyright holder. To view a copy of this licence, visit http:// creat iveco mmons. org/ licen ses/ by/4. 0/. 

© The Author(s) 2022 

**Scientific Reports** |          (2022) 12:865  | https://doi.org/10.1038/s41598-022-04796-w Content courtesy of Springer Nature, terms of use apply. Rights reserved 

10 

## Terms and Conditions 

Springer Nature journal content, brought to you courtesy of Springer Nature Customer Service Center GmbH (“Springer Nature”). Springer Nature supports a reasonable amount of sharing of  research papers by authors, subscribers and authorised users (“Users”), for smallscale personal, non-commercial use provided that all copyright, trade and service marks and other proprietary notices are maintained. By accessing, sharing, receiving or otherwise using the Springer Nature journal content you agree to these terms of use (“Terms”). For these purposes, Springer Nature considers academic use (by researchers and students) to be non-commercial. 

These Terms are supplementary and will apply in addition to any applicable website terms and conditions, a relevant site licence or a personal subscription. These Terms will prevail over any conflict or ambiguity with regards to the relevant terms, a site licence or a personal subscription (to the extent of the conflict or ambiguity only). For Creative Commons-licensed articles, the terms of the Creative Commons license used will apply. 

We collect and use personal data to provide access to the Springer Nature journal content. We may also use these personal data internally within ResearchGate and Springer Nature and as agreed share it, in an anonymised way, for purposes of tracking, analysis and reporting. We will not otherwise disclose your personal data outside the ResearchGate or the Springer Nature group of companies unless we have your permission as detailed in the Privacy Policy. 

While Users may use the Springer Nature journal content for small scale, personal non-commercial use, it is important to note that Users may not: 

1. use such content for the purpose of providing other users with access on a regular or large scale basis or as a means to circumvent access control; 

2. use such content where to do so would be considered a criminal or statutory offence in any jurisdiction, or gives rise to civil liability, or is otherwise unlawful; 

3. falsely or misleadingly imply or suggest endorsement, approval , sponsorship, or association unless explicitly agreed to by Springer Nature in writing; 

4. use bots or other automated methods to access the content or redirect messages 

5. override any security feature or exclusionary protocol; or 

6. share the content in order to create substitute for Springer Nature products or services or a systematic database of Springer Nature journal content. 

In line with the restriction against commercial use, Springer Nature does not permit the creation of a product or service that creates revenue, royalties, rent or income from our content or its inclusion as part of a paid for service or for other commercial gain. Springer Nature journal content cannot be used for inter-library loans and librarians may not upload Springer Nature journal content on a large scale into their, or any other, institutional repository. 

These terms of use are reviewed regularly and may be amended at any time. Springer Nature is not obligated to publish any information or content on this website and may remove it or features or functionality at our sole discretion, at any time with or without notice. Springer Nature may revoke this licence to you at any time and remove access to any copies of the Springer Nature journal content which have been saved. 

To the fullest extent permitted by law, Springer Nature makes no warranties, representations or guarantees to Users, either express or implied with respect to the Springer nature journal content and all parties disclaim and waive any implied warranties or warranties imposed by law, including merchantability or fitness for any particular purpose. 

Please note that these rights do not automatically extend to content, data or other material published by Springer Nature that may be licensed from third parties. 

If you would like to use or distribute our Springer Nature journal content to a wider audience or on a regular basis or in any other manner not expressly permitted by these Terms, please contact Springer Nature at 

onlineservice@springernature.com 

