# VIVA DEFENSE — Cucumber Grading & Sorting System (FYP 1)

**Candidate:** Hafiz Adha bin Mohd Azahari (S2191266)  
**Supervisor:** Dr. Zati Hakim Azizul Hasan  
**Panel:** Dr. Narsimlu Kemsaram · Dr. Woo Chaw Seng

**Viva posture:** Answer with "why." Every answer traces back to the food standard (UN/ECE FFV-26), a literature number, or the problem statement. Acknowledge gaps honestly, then say what FYP 2 fixes. Never bluff.

---

## PANELIST PROFILES

**Dr. Woo Chaw Seng** — Image processing, colour spaces, ML metrics. Likely questions: "Why HSV not CIELAB?", "How were thresholds derived?", "Why not a CNN?", "Your mAP is too lenient."

**Dr. Narsimlu Kemsaram** — Robotics, real-world deployment. Likely questions: "Can this work outside the lab?", "15 seconds is too slow.", "What if the robot fails?"

---

## PART 1 — THE BIG QUESTIONS

---

### Q: "Why a machine vision pipeline? Why not just train one big CNN to output A/B/C directly?"

*"The main reason is traceability. My problem statement requires 100% traceability — every grade needs to be explainable. My pipeline can tell you: 23% of the surface is yellow, the curvature ratio is 0.17, and there's a 28 mm scar — therefore Grade B. A CNN just says Grade B. There's no way to verify that or trace it back to the standard.*

*The second reason is that the food standard itself, UN/ECE FFV-26, is rule-based — it specifies exact percentages and dimensions. So implementing those rules directly is actually the most faithful representation of the standard.*

*And there's another long-term benefit: my pipeline automatically generates labelled data. Every cucumber that passes through gets a measurement record — curvature ratio, yellow percentage, defect size, and a final grade. After processing enough cucumbers, that data can be used to train an ML model later. So the rule-based system actually sets up the machine learning upgrade — you can't get there without the measurements first."*

---

### Q: "Why rule-based grade fusion? A trained classifier would be more flexible."

*"Two reasons. First, I don't have the labelled dataset yet — a trained fusion model needs cucumbers labelled with grades and all three measurements together. That's a FYP 2 task.*

*Second, and more importantly, the grading rules are defined by an international standard. A trained model might learn something like 'a slightly crooked cucumber with no defects can still be Grade A' — but the standard explicitly says no. Rules are the only approach that guarantees I'm following the standard exactly. Once FYP 2 has real graded data, adding a data-driven layer becomes more defensible. But right now, rules are the correct choice."*

---

### Q: "Why Waterfall methodology? Agile would let you adapt."

*"The phases in my project have strict dependencies. I can't build the curvature analysis module before I have validated segmentation masks — because the module runs on those masks. I can't build the grading logic before the analysis modules are working. There's no sprint boundary where I can work on two phases in parallel.*

*Also, my requirements aren't uncertain — they're fixed by FFV-26 and the stakeholder agreement. Agile is valuable when you're iterating on unclear requirements. Mine are clear, so Waterfall is the right fit."*

---

### Q: "You said Waterfall, but then you mentioned revisiting your modules. Isn't that a contradiction?"

*"I think the distinction is between iterating within a phase versus going back across a phase boundary.*

*Within a phase, I absolutely iterate — for example, while building the curvature module, I might adjust the closing kernel size or tweak the RMS calculation. That's just normal engineering refinement, and Waterfall doesn't prevent that.*

*What I won't do is go back and retrain the segmentation model after the analysis modules are already built on top of it. That would cascade into everything — new masks, new curvature measurements, new integration tests. Once a phase exit gate is crossed, the cost is too high to go back. That boundary is the core of Waterfall.*

*And yes, I designed based on my current requirements. If requirements change significantly, that's handled through a formal change request — not ad hoc rework mid-pipeline."*

---

## PART 2 — CUCUMBER SEGMENTATION (YOLOv11-seg)

---

### Q: "Why YOLOv11? It's very new. Why not Mask R-CNN?"

*"Two reasons. First, empirical performance — it achieved mAP@50 of 0.953 on my own validation data. Proven means validated for the specific task, not just having a long publication history.*

*Second, speed. Mask R-CNN operates at around 5 FPS. My cycle time requirement is 15 seconds per cucumber. YOLOv11 runs at about 200 milliseconds per image — roughly 25 times faster than Mask R-CNN. Using Mask R-CNN would actually violate my own NFR before I even start.*

*And there is peer-reviewed evidence for cucumbers specifically — Liu et al. 2025 benchmarked YOLOv11 against v3, v5, v6, v7, v8, and Faster R-CNN on cucumber disease detection, and YOLOv11 outperformed all of them."*

---

### Q: "Why do you only use YOLO for all your AI models? Why not explore other architectures?"

*"Two reasons — consistency and evidence.*

*On consistency: both perception tasks use the same Ultralytics YOLO framework. That means one training pipeline, one inference framework, consistent output formats, and a single dependency in my ROS 2 codebase. If I mixed frameworks — Mask R-CNN for segmentation and EfficientDet for defect detection, for example — I'd be managing two separate training environments and two different output parsers to integrate into the pipeline. The unified framework reduces integration complexity significantly, which matters for a two-semester FYP.*

*On evidence: Liu et al. 2025 specifically benchmarked YOLOv11 against seven other architectures on cucumber visual analysis and it outperformed all of them. That's direct peer-reviewed evidence for my domain, not just a general benchmark. And YOLO's speed advantage is consistently documented — sub-200ms inference per frame compared to Mask R-CNN's 200ms or more.*

*There's also a practical fit: YOLO provides two specific model variants I actually need — YOLOv11-seg for instance segmentation and YOLOv11-obb for oriented bounding box detection. Both tasks are covered by the same family. If a comparative ablation study across architectures is required, that's a reasonable FYP 2 evaluation contribution."*

---

### Q: "1,400 images is too small for deep learning. Your model is probably overfitting."

*"I addressed this with three things. First, transfer learning — the backbone was pretrained on COCO, so it already understands elongated objects and surface textures. I'm fine-tuning, not training from scratch, which drastically reduces the data requirement.*

*Second, heavy augmentation — mosaic, mix-up, copy-paste, HSV jitter, rotation, scaling. These effectively expand the training distribution.*

*Third, the result itself proves generalisation. The mAP of 0.953 was on a held-out test split that the model never saw. If it was overfitting, validation loss would diverge from training loss — but my loss curves show clean convergence. Early stopping at patience 40 also prevented overtraining."*

---

### Q: "You annotated 1,400 images yourself. Single annotator means systematic bias. How do you know your labels are reliable?"

*"That's a fair point — I was the sole annotator, so there's no inter-annotator agreement score. I'll be honest: that's a limitation. What I'd say in mitigation is that cucumber segmentation is a low-ambiguity task. The boundary between a cucumber and a controlled background is visually unambiguous — it's not like medical imaging where two radiologists can genuinely disagree on a tumour boundary. The semantic question is binary: is this pixel cucumber or not?*

*I also did spot-check reviews of my own annotations at different sessions to check for consistency drift. The consistency of the 0.953 mAP across both the validation set and the test set suggests the labels are reliable enough for the model to generalise. A proper inter-annotator study — having a second person annotate 10 to 15% of the dataset and measuring IoU agreement — is a FYP 2 quality improvement."*

---

### Q: "What was your train/validation/test split? Did you hold out a true test set, or did you tune on validation and report that as your result?"

*"I used approximately a 70/20/10 split — around 980 training, 280 validation, and 140 test images. The test set was completely held out and never touched until the final evaluation. The 0.953 mAP figure comes from that held-out test set, not the validation set.*

*Augmentation was applied only to training images — not validation or test — so there's no data leakage across splits. The validation set was used only for early stopping and monitoring training convergence. The fact that validation mAP also converged to about 0.94 — consistent with the test result — confirms the test result isn't a fluke."*

---

### Q: "Why deep learning for segmentation? Colour thresholding would work on a green cucumber."

*"For one cucumber in isolation, yes, thresholding would work. But the sorting tray has multiple cucumbers that may be touching each other. Colour thresholding gives you one merged blob — it can't separate two green cucumbers sitting next to each other. Instance segmentation is the only approach that gives each cucumber its own individual mask, regardless of how many are touching. And I need individual masks because each cucumber is graded independently."*

---

### Q: "Why mAP@50? Commercial systems use mAP@50:95."

*"mAP@50:95 rewards pixel-perfect boundary precision. But my downstream analysis — colour percentage and curvature ratio — are summary statistics over the mask area. A slightly imprecise boundary changes the colour percentage by less than 0.1% on a typical cucumber. So the question I actually need to answer is: does the mask cover the cucumber body? mAP@50 answers that. I do have the mAP@50:95 figure from training — it's around 0.65 to 0.75 — and I'm transparent about both numbers."*

---

## PART 3 — CURVATURE ANALYSIS (Skeleton-Chord RMS)

---

### Q: "Why RMS deviation? Menger curvature or polynomial fitting would be more rigorous."

*"The food standard asks one specific question: is this cucumber bent more than 10 millimetres per 10 centimetres of length? That's a single global number, not a detailed curvature profile along the cucumber. Menger curvature and spline fitting give you a local curvature at every point along the cucumber — which is more information than the standard actually asks for.*

*RMS deviation divided by chord length gives me one dimensionless ratio that maps directly to that rule. And this isn't arbitrary — Kashyap et al. 2022 compared four curvature metrics and found RMS correlated significantly with the geometric property of interest at p less than 0.001. The simpler tortuosity index had p equal to 0.86 — no correlation at all."*

---

### Q: "YOLOv11 masks have ragged edges. A jagged skeleton will inflate your RMS and misclassify straight cucumbers as crooked. What are you going to do about it?"

*"I've actually already addressed this in the design with three layers.*

*First, morphological closing is applied to the mask before skeletonization. That's a dilation followed by erosion — it smooths the boundary so jagging of plus or minus 2 pixels becomes about plus or minus 0.5 pixels before the skeleton is computed.*

*Second, the skeleton by definition lives in the interior of the mask — it's equidistant from both edges. Jagging that's randomly distributed on both sides tends to cancel out rather than push the skeleton in one direction.*

*Third, and this is the key mathematical point: RMS divides the deviation by the full spine length. So 10 noisy points in a 300-point spine only increase RMS by about 2%. The same 10 noisy points would increase max deviation by 50%. RMS is specifically chosen because it's noise-resistant — noise is averaged out, not amplified.*

*And if those three layers are still not enough, there are two more options I can apply: increase the closing kernel from 3×3 to 5×5, or apply Savitzky-Golay smoothing on the spine coordinate sequence. Both are one-line parameter changes, no architectural rework needed.*

*This is also empirically validated — Clement et al. 2013 applied this exact method to 360 real-world cucumbers under natural lighting with imperfect masks and achieved 99% classification accuracy."*

---

### Q: "Why do you use that specific derived metric for curvature? Is it based on actual grading standards? Is it mathematically justifiable?"

*"Yes to both — and this is actually the strongest part of the curvature design, so let me walk through it.*

*Start with the standard. FFV-26 specifies curvature as: the bend of the cucumber shall not exceed 10 millimetres measured over a 10 centimetre length. That is a geometric deviation — the perpendicular distance from the body of the cucumber to a straight reference line — expressed as a ratio over a fixed length. It is not asking for calculus-based curvature. It is asking for a deflection ratio.*

*My metric operationalises exactly that. I take the medial axis skeleton as a proxy for the cucumber body, draw a chord from tip to tip as the straight reference line, measure the perpendicular deviation of every spine point from that chord, and compute RMS over the full length. Dividing by chord length makes it dimensionless and directly comparable to the standard's own ratio — millimetres per millimetres.*

*On the mathematical justification: the formal definition of mathematical curvature is kappa equals the second derivative of the path divided by one plus the first derivative squared, to the power of three halves. That gives curvature at a single point — a local measure. The standard is not asking where the bend is or how sharp the bend is at a specific point. It is asking whether the overall shape deviates too much from straight across the full length. A global summary statistic — RMS — is the mathematically correct tool for a global criterion. Point curvature would answer the wrong question.*

*RMS specifically, rather than mean or maximum deviation: RMS is the standard measure for deviation from a reference in signal processing and geometry. It weights larger deviations more heavily than small ones because of the squaring — which is appropriate here, since a large concentrated bend is worse than many small distributed wiggles of the same mean. Maximum deviation amplifies noise as shown earlier. Mean deviation is insensitive to the shape of the distribution. RMS is the balanced choice.*

*Kashyap et al. 2022 provides independent validation — they tested four curvature metrics on real geometries and RMS showed significant correlation at p less than 0.001. That confirms it is not just geometrically motivated but empirically validated."*

---

### Q: "Pixel discretization causes staircase error in the skeleton. Doesn't that bias every cucumber's RMS?"

*"Yes, the staircase effect is real. But the magnitude is very small — worst case for a 300-pixel spine, it contributes about 0.17% to the curvature ratio. My STRAIGHT threshold is 3%, so the staircase noise is about 18 times smaller than the threshold. It's also a constant bias — it affects every cucumber equally. So when FYP 2 calibrates the thresholds against human-graded samples, this bias gets absorbed automatically. Clement et al. operated on the same pixel grid and still achieved 99% accuracy."*

---

### Q: "FFV-26 says ≤10mm bend per 10cm — that's 10%. Why is your STRAIGHT threshold only 3%? Where does 3% come from?"

*"This is an important distinction. The standard specifies maximum deviation — the highest point of the bend. My metric is RMS deviation, which is mathematically smaller than maximum deviation for the same shape.*

*For a uniformly bent parabolic curve, RMS is roughly 73% of the maximum deviation. So the standard's 10% maximum deviation limit converts to approximately 7% RMS. My STRAIGHT threshold of 3% is more conservative than that equivalent — it's a deliberate starting point, not a derived exact value. The intent is to make sure no cucumber that the standard would classify as too curved slips through as Grade A while we're still in the proof-of-concept stage.*

*The 15% CROOKED threshold is where Grade C starts — it's roughly double the standard's Class I limit, which is appropriate for a Grade C hard reject. These are placeholder values. FYP 2 will calibrate them against human-graded samples, and the numbers will shift to match the standard's actual perceptual boundaries. But the current direction is conservative — stricter than the standard for Grade A, which is the food-safe direction."*

---

### Q: "What if the cucumber isn't lying flat on the tray? A tilted cucumber would project a false curve in 2D."

*"That's a real concern. The curvature analysis assumes the cucumber is lying approximately flat — it measures the 2D skeleton in the image plane. A cucumber propped up at an angle would appear shorter and potentially show curvature in the 2D projection even if it's straight in 3D.*

*In practice, the tray surface physically constrains cucumbers to lie mostly flat under their own weight — a cucumber doesn't easily balance on its end. But for edge cases, a depth channel check is a FYP 2 mitigation: the Astra camera provides depth data, so I can verify that the cucumber's depth profile is within a flatness tolerance before running curvature analysis. Any tilted specimen would be flagged and re-positioned rather than graded on a bad projection."*

---

### Q: "Why not train a CNN to classify straight / slightly crooked / crooked?"

*"Same fundamental issue as before — the standard specifies a measurement, not a label. FFV-26 says less than or equal to 10 millimetres bend per 10 centimetres. My skeleton method outputs exactly that ratio. A CNN tells me 'slightly curved' — there's no way to go from that label to centimetres.*

*Also, the three classes are already very well-separated: STRAIGHT is 0 to 3%, SLIGHTLY CROOKED is 3 to 15%, CROOKED is 15% and above. Those are wide bands with clear boundaries. A CNN would just learn to approximate the same geometric threshold my formula computes exactly — so why add the complexity and data requirement?"*

---

## PART 4 — HSV COLOUR ANALYSIS

---

### Q: "Why HSV? CIELAB is the international standard for food colour measurement."

*"CIELAB is designed for situations where colour differences are very small and you need perceptual uniformity to resolve them. Nuraini et al. 2023 needed CIELAB combined with HSV because adjacent tomato ripeness stages are only 10 to 20 degrees apart in hue — very subtle differences.*

*My task is simpler. Green sits at roughly H 90 to 130 degrees, and yellow at H 15 to 30 degrees — that's about 70 degrees of separation. HSV alone is more than sufficient to discriminate those two colours.*

*CIELAB also requires white-point calibration per camera using a calibrated colorimeter. In a student lab environment, that hardware isn't available. HSV gives me equivalent discriminative power without that calibration overhead."*

---

### Q: "How do you calibrate the HSV thresholds? How do you handle different lighting conditions?"

*"For FYP 1, the system operates under a controlled light hood that constrains the lighting temperature and intensity. So calibration isn't critical at this stage.*

*For FYP 2, I plan a two-step calibration. First, white-balance normalisation at startup — place a grey reference card on the tray, capture one frame, compute the per-channel mean of the grey region, and apply a multiplicative correction to all subsequent frames. This removes colour cast from different lighting conditions. One card, one frame, done.*

*Second, threshold refinement on real cucumbers — capture 50 to 100 cucumbers with known yellowing percentages measured by hand, plot HSV pixel counts against those measurements, and adjust thresholds until they correlate within around 5%. This is the same calibration workflow Nuraini et al. used before their production deployment."*

---

### Q: "Your HSV thresholds look arbitrary."

*"They're actually derived from the OpenCV HSV gamut geometry. Pure yellow in OpenCV HSV sits at H 15 to 25 degrees, so H less than 20 is the centre of that yellow range. The saturation threshold of S greater than or equal to 50 is the minimum at which the hue channel is reliable — below that, the pixel is too desaturated to distinguish yellow from faded green. The border zone thresholds target the ambiguous region where faded yellow and lime green overlap. The glare gate targets near-white pixels — very low saturation, very high brightness.*

*For the grade percentages, I use 5% and 20% instead of the standard's 10% and 33% deliberately — more conservative thresholds bias toward rejection, which is the food-safe direction. False rejection wastes one cucumber. False acceptance is a food safety failure. FYP 2 calibration will bring those values closer to the standard's actual boundaries."*

---

### Q: "FFV-26 says 10% yellow for Grade B and 33% for Grade C. Your system uses 5% and 20%. You're downgrading cucumbers the standard would accept — that causes real commercial harm."

*"I understand why that looks wrong, and I want to be transparent about it. There are two reasons the thresholds are more conservative.*

*First, my camera only sees the top face of the cucumber. If 5% of the visible top surface is yellow, the total yellowing across the whole surface — including the underside — could realistically be closer to 10%. So the 5% visible threshold is actually approximating the standard's 10% total surface threshold, compensating for the single-view limitation.*

*Second, HSV colour segmentation can occasionally misclassify greenish-yellow or over-lit regions as yellow, especially before full calibration. Tighter thresholds absorb that sensor noise in the food-safe direction.*

*I acknowledge that FYP 2 calibration needs to establish the exact relationship between visible HSV yellow percentage and the standard's assessed total surface percentage. Once that calibration exists, the thresholds can be adjusted to correctly match 10% and 33%. Until then, conservative is the safer choice."*

---

### Q: "One of your cited papers extracts colour space features and trains a classifier on top. Why didn't you do the same thing?"

*"I think you're referring to Nuraini et al. 2023 — they extracted CIELAB and HSV features from tomato images and trained an LDA classifier to identify six ripeness stages. That approach makes complete sense for that problem, because the end goal there is a category — 'this tomato is at stage 3.' The classification is the result.*

*For my system, the colour criterion in FFV-26 is not a category. It's a measurement: what percentage of the surface is yellow? The standard says Class I allows less than 10% yellowing. A classifier trained on colour features would output 'Grade A' or 'Grade B' — it cannot output '7.3% yellowing.' There is no path from a trained colour classifier to the percentage the standard actually specifies.*

*My HSV pixel counting is feature extraction — I am extracting the yellow pixel ratio from the colour space. The difference is I use it directly as the measurement the standard requires, instead of feeding it into a classifier that would then learn to approximate a threshold I can already compute exactly. Why add a learning step to approximate something I can measure directly?*

*There's also a data issue. Training a colour classifier for cucumber grading would need labelled cucumbers with ground-truth grade assessments. That dataset doesn't exist yet. My pixel counting approach requires zero training data for the colour module — it works from the first cucumber."*

---

### Q: "HSV is sensitive to lighting. Your system breaks outside the lab."

*"Three mitigations are already in place or planned. First, the industrial light hood constrains the lighting in deployment. Second, the glare gate — if over-exposure makes colour analysis unreliable, the system flags and rejects that image rather than producing a wrong grade silently. Third, the white-balance calibration step in FYP 2 handles different lighting environments at startup. FYP 1 is correct under controlled conditions. Lighting robustness is a documented FYP 2 task."*

---

## PART 5 — DEFECT DETECTION (YOLOv11-obb) + THE SWITCH

---

### Q: "Why object detection for defects? A classifier got 93%. Isn't that simpler?"

*"A classifier tells you a defect exists. The food standard asks how large it is. FFV-26 specifies Class I allows up to 3 centimetres of scar length, and Class II allows up to 4 square centimetres of total scar area. A label of 'defect present' has no path to centimetres — regardless of how accurate the classifier is.*

*OBB detection gives me what I actually need: instance count for the binary rot decision, OBB major axis for scar length in millimetres, and OBB area for scar area in square millimetres. Those map directly to the standard's clauses."*

---

### Q: "You already use colour spaces for yellowing detection. Why not just use colour spaces for defect detection too? Why do you need a whole detection model?"

*"The yellowing analysis works with colour because yellow has a very clear, consistent HSV signature — H 15 to 30 degrees, good saturation. You can draw a reliable line around it in colour space.*

*Scars don't have that. A scar on a cucumber is essentially the same green as the surrounding skin — the difference is in surface texture and geometry, not hue. If I tried to threshold for 'slightly darker green patches,' I'd get false positives from every shadow, every depth contour, and every lighting gradient on the surface. The colour difference between a scar and a lit area on a curved surface can be smaller than the colour difference between two healthy spots under slightly different illumination.*

*Rots are brown-black, but dirt and shadows look the same in HSV. A trained detector learns the visual pattern of a rot — its shape, texture, and spatial context — not just its colour in isolation.*

*There's also a fundamental output problem. Even if colour segmentation correctly flagged defective pixels, I'd get a blob — not a defect instance with a dimension. FFV-26 asks for scar length in centimetres. To go from a colour blob to a length, I'd need connected component analysis, shape fitting, and separation of touching defects. That's essentially rebuilding a detection pipeline from scratch, less reliably. Using a trained OBB detector does it directly and correctly."*

---

### Q: "How do defects actually appear in your colour analysis? Does the colour analysis pick them up at all?"

*"The colour analysis and defect detection are completely separate modules — they don't interact. The colour analysis only measures yellow pixels against the total cucumber area. It doesn't look for defects.*

*But your question is interesting — do defects accidentally register in the colour analysis? It depends on the defect type. A brown rot patch has some reddish-brown hue that sits in a different HSV range from both green and yellow — it would mostly be excluded from both the green count and the yellow count, essentially becoming 'unaccounted for' pixels. A scar, which is roughly the same colour as the cucumber, would register as green and not affect the yellow percentage at all.*

*So the short answer is: defects don't meaningfully contaminate the colour analysis. The two modules measure independent things — one measures how yellow the surface is, the other detects structural damage instances. On the dashboard, they're displayed as separate overlays — yellow pixel highlighting from the colour module, and OBB annotations from the defect module — on top of the same segmentation mask."*

---

### Q: "Why did you switch from segmentation to OBB detection for defects? You used segmentation for cucumbers."

*"The main reason is measurement units. The choice of model follows what the downstream measurement requires.*

*For cucumbers, I need a per-pixel mask — because colour percentage and curvature analysis both run over the full mask area. A bounding box crop would include background pixels and corrupt those measurements. So segmentation is required there.*

*For defects, I need scar length in centimetres and scar area in square centimetres. OBB gives me the major and minor axes directly — I convert those to real-world units using the known pixel-to-millimetre ratio. Segmentation would give me a pixel count, which I'd then have to convert relative to cucumber size — an extra step that introduces measurement-unit mismatch. OBB is the right tool for that specific output unit.*

*There's also a secondary benefit: segmentation models are heavier in memory and inference time. For defects, pixel-level precision adds no value, so switching to OBB also helps balance accuracy and latency within my 15-second cycle time."*

---

### Q: "You changed your defect module. You contradicted your own methodology."

*"I'd actually frame it as correcting a design error, not contradicting the methodology.*

*The original design measured defect severity as a surface fraction — 10% or 33% thresholds. When I traced those numbers back to FFV-26 during FYP 2 planning, I found that those percentages are in the Colour clause, not the Defects clause. The Defects clause specifies absolute dimensions — centimetres and square centimetres. So the original design had imported a metric from one clause and applied it to a completely different criterion.*

*The switch fixes that unit mismatch. It's the right engineering decision to catch it now, before FYP 2 training starts. If I had trained the model first and then found this error, I'd have to relabel the entire dataset and retrain."*

---

### Q: "You said OBB major axis gives scar length in millimetres. How? What's your pixel-to-mm conversion and how was it established?"

*"The pixel-to-mm ratio is established once during setup calibration. You place a reference object of known dimensions — a ruler or a calibration card — on the tray at the same height as where cucumbers will sit. Capture one frame, measure the known object in pixels, divide by the real-world size. That gives you the pixels-per-millimetre ratio, which is stored and applied to all measurements during operation.*

*Since the camera is mounted at a fixed height above the tray, the working distance is constant for every cucumber. The only variable is that a thicker cucumber sits slightly higher — a cucumber that's 4 cm in diameter sits about 2 cm higher than the tray surface. At a working distance of around 50 cm, that 2 cm height change introduces roughly a 4% scale error. For FYP 1, that's within acceptable tolerance. FYP 2 can address this more precisely by using the depth channel to compute a per-cucumber working distance and adjusting the scale factor accordingly."*

---

### Q: "The standard says 'practically free from decay.' Doesn't 'practically' allow some rot tolerance?"

*"'Practically free' is a defined term in UN/ECE standards language, and the key is what appears in Section 4 — the Tolerances table. UN/ECE only lists criteria with non-zero tolerance in that table. The rot and decay criterion does not appear in Section 4 at all. That absence is the standard's way of saying zero tolerance.*

*'Practically' only acknowledges that invisible, microscopic subsurface decay can't be detected by visual inspection. It doesn't introduce any percentage allowance for visible rot. Any visible rot disqualifies the cucumber."*

---

### Q: "Your defect model isn't trained. One criterion always returns 'no defects.' This is not a complete system."

*"The architecture is complete — the interface is defined, the OBB scoring logic is implemented, the grade fusion node accepts and processes DefectResult, and the dashboard renders defect annotations. I've verified all of this with controlled stub outputs.*

*What's missing is the trained weight file. I deferred that to FYP 2 deliberately — OBB annotation requires oriented boxes aligned to the scratch direction, and rushing that annotation produces incorrect orientations that would corrupt dimensional measurements. Annotation quality matters more than speed here.*

*FYP 1 deliverable is an architecture-validated proof-of-concept. FYP 2 deliverable is the trained model and full evaluation."*

---

## PART 6 — RULE-BASED GRADE FUSION

---

### Q: "Rule-based systems are brittle. A trained fusion model would be more accurate."

*"I'd need labelled data first — cucumbers with ground-truth grades and all three measurements. That dataset is a FYP 2 task. More fundamentally, the grading rules are legally defined by an international standard. A trained model might accidentally violate them in ways I can't predict or detect. Rules guarantee 100% compliance. Once FYP 2 delivers that calibrated data, adding a data-driven layer becomes a reasonable next step."*

---

### Q: "A slightly crooked cucumber with perfect colour and no defects gets Grade B. Shouldn't it be Grade A with a minor penalty?"

*"That's actually how the standard works — Class I requires all three criteria to pass simultaneously. If any one criterion fails the Class I threshold, the cucumber is Class II regardless of how well it performs on the other two. I'm implementing FFV-26 faithfully. The individual measurement values are all recorded in the output, so users can sub-sort within Grade B if they want — but the grade assignment itself follows the standard."*

---

## PART 7 — NFR DEFENSES

---

### NFR 1 — Grading Accuracy ≥ 80% (not yet measured)

**Q: "You haven't measured your core accuracy claim."**

*"This is a proof-of-concept, not a validated product. The 80% target comes from the human inter-rater baseline — trained graders only agree about 80 to 85% of the time with each other. Setting the target higher would be claiming the system outperforms humans, which I can't support at this stage.*

*What I can show is the segmentation result: mAP@50 of 0.953. That's the critical upstream proxy — you cannot grade what you cannot segment. Exceeding that NFR by 10 percentage points gives strong evidence that the foundation is sound. Full grading accuracy evaluation needs a physical setup, a human grader panel, and a proper test dataset. Those are all FYP 2 prerequisites."*

---

### NFR 2 — Segmentation mAP@50 ≥ 85% → ACHIEVED: 0.953

**Q: "140 test images gives high-variance mAP. Your number could just be noise."**

*"The validation set of about 280 images also converged to around 0.94 — consistent with the test result. More importantly, the result is 0.953 against a threshold of 0.85 — that's a 10-point margin. Even with statistical uncertainty from a small test set, it's highly unlikely the true performance is below 0.85. Cross-validation is a planned FYP 2 improvement."*

---

### NFR 3 — Defect Detection mAP@50 ≥ 70% (FYP 2)

**Q: "70% means 30% of defects are missed. Missing a rot is a food safety failure."**

*"For the rot class specifically, there's a safety guarantee that goes beyond model accuracy. The rot veto in my grading logic is binary and unconditional — any detected rot instance triggers Grade C immediately, no size threshold. A missed rot is a detection failure at the model level, but a detected rot is an unconditional reject.*

*For FYP 2, I'll also apply per-class weighted loss to favour rot recall, and lower the confidence threshold specifically for the rot class — both standard techniques for safety-critical class imbalance."*

**Q: "You revised the NFR from 0.75 to 0.70. Isn't that lowering the bar?"**

*"The revision is grounded in the closest published benchmark I could find: Paewboontra and Nimsuk 2024, two-class produce defect detection on 917 images — three times my dataset size — with a best defect F1 of 0.63 using YOLOv5-seg. Setting my NFR at 0.75 would require outperforming the literature on less data with no evidence to support that. 0.70 is above the published benchmark and still requires real improvement from YOLOv11's advances. It's ambitious, not lenient."*

---

### NFR 4 — Cycle Time ≤ 15 s (FYP 2)

**Q: "Industrial sorters process 3–5 cucumbers per second. 15 seconds is commercially useless."**

*"I'd agree — 15 seconds is not commercial throughput. My 15-second budget breaks down as roughly 1 second for vision, 0.5 to 2 seconds for ROS 2 overhead, 1 to 3 seconds for MoveIt planning, and 5 to 10 seconds for arm motion at safe student prototype speeds. That arm motion time is a hardware constraint — stepper motors at conservative speeds. It's not a software problem.*

*This FYP answers the grading accuracy question. Throughput is a separate hardware replacement problem. Commercial speed would require a GPU for inference, an industrial arm, and pipelined operation. None of those changes touch the vision pipeline at all."*

---

## PART 8 — SYSTEM DESIGN & SCALABILITY

---

### Q: "Can your system scale to other produce species, or is it just for cucumbers?"

*"The architecture is species-agnostic — only the parameters are species-specific. There are basically three things that would change for a different species.*

*First, the segmentation model would need retraining on the new species — maybe 1,000 to 1,500 images. But the pipeline just accepts a weight file, so that's a swap, not a redesign.*

*Second, the analysis module thresholds would need recalibration. For a species that naturally curves, like a banana, I'd recalibrate the STRAIGHT threshold to account for that natural shape. For a species with natural surface colour variation, I'd recalibrate the HSV gate.*

*Third, the grade fusion rules would reference the relevant standard for that produce type. The rule structure itself — all Class I passes means Grade A, any veto means Grade C — is consistent across most UN/ECE produce standards.*

*What doesn't change is the pipeline architecture, the ROS 2 nodes, the grade fusion logic, or the robot interface. It's more of a recalibration exercise than a re-engineering one."*

---

## PART 9 — DEPLOYMENT & ROBOTICS (Dr. Narsimlu)

---

### Q: "Your robot integration is only simulated in Gazebo. What real engineering challenges do you expect?"

*"Three specific challenges, all scoped to FYP 2.*

*First, hand-eye calibration. In simulation, the pixel-to-robot-frame transform is defined in the URDF. On the physical robot, it has to be measured empirically — standard checkerboard calibration across multiple arm poses. Without that, the arm picks at systematically offset positions.*

*Second, gripper-cucumber contact. Real cucumbers vary in diameter from about 2 to 4 centimetres and have different stiffness. The gripper gap needs to be tuned against actual cucumbers. Simulation can't predict that.*

*Third, IR depth noise on curved waxy surfaces. The Astra camera uses structured IR, and curved shiny surfaces cause specular reflections that create depth dropouts near curved edges. My depth projection node needs to use median pooling over a centroid region rather than a single pixel for a stable pick height. That noise pattern simply doesn't appear in Gazebo.*

*Simulation validates the logic — trajectory sequences, bin positions, collision objects, grade-to-bin routing — before hardware is touched."*

---

### Q: "Why ROS 2 for a simple two-node pipeline?"

*"Three reasons. First, MoveIt 2 requires ROS 2 — it's not separable. Bypassing ROS 2 means reimplementing the MoveIt interface from scratch, which is a much bigger task.*

*Second, my three analysis nodes — curvature, colour, and defect — run in parallel via pub-sub fan-out. A serial script would execute them one after another. ROS 2 lets me run them simultaneously, so total analysis time is the maximum of the three, not the sum.*

*Third, ROS Bag logging records every topic automatically. I can replay any problematic grading run offline without the physical robot present — which is very useful for debugging."*

---

### Q: "What happens if the model fails to detect a cucumber? Does the arm try to pick empty space?"

*"Three layers of protection. First, any detection below 0.5 confidence is discarded before publishing. Second, a sanity check verifies that each detection has a plausible cucumber aspect ratio — between 1.5 and 5 to 1 — and a reasonable area. A shadow or tray edge would fail that check. Third, the arm controller only executes when it receives a GradeResult message. If nothing is detected and nothing is published, the arm stays at its rest pose. Inaction is the safe failure mode."*

---

### Q: "A real tray has 5–10 cucumbers. Your architecture only handles one at a time."

*"Actually, the vision pipeline handles all of them in one pass. YOLOv11 outputs a CucumberDetectionArray — all instances from a single frame. All three analysis nodes process every instance simultaneously. The arm is the sequential part — it sorts them one by one after they're all graded. For a 5-cucumber tray, all 5 are graded in about 1 second, and the arm sorts them sequentially from there. The vision pipeline is never the bottleneck."*

---

## PART 10 — KNOWN LIMITATIONS & SYSTEM GAPS

---

### Q: "Your camera only sees one side of the cucumber. Defects or yellowing on the underside are completely invisible to you. How can you grade a cucumber you've only half-seen?"

*"That's correct — and it's a known limitation. The camera sees the top face only. The underside is not observed.*

*Two things to say in defence. First, FFV-26's own visual inspection protocol typically involves cucumbers resting on a conveyor surface with inspectors viewing from above and the sides — the standard itself has the same single-position observability constraint. A single-pass visual inspection is how commercial grading lines work too.*

*Second, I've already compensated for this in the colour thresholds: I use 5% instead of the standard's 10% precisely because single-view underestimates total surface yellowing. For defects, the limitation affects recall — some real defects go undetected — not precision. No false positives are generated.*

*The fix in FYP 2 is a conveyor flip mechanism or a second camera mounted below a transparent tray. The pipeline doesn't need any changes to accommodate a second view — it processes whatever images it receives."*

---

### Q: "FFV-26 also specifies size categories based on length. Your system doesn't grade by size. Your output isn't a complete FFV-26 grade."

*"That's true — size grading was scoped out of FYP 1. FFV-26 does define length categories, and a fully compliant label would include both a quality grade and a size designation.*

*The infrastructure is already there though. The segmentation mask gives me the bounding dimensions of each cucumber, and with the pixel-to-mm calibration in place, extracting length is a straightforward calculation — it's essentially the major axis of the segmentation mask converted to millimetres. It's a relatively small addition in FYP 2, not a new module. FYP 1 focused on proving the three quality criteria — curvature, colour, and defects — which are the harder and more novel part of the problem."*

---

### Q: "You claim a ≤15 second cycle time, but you haven't measured it. Have you actually timed your pipeline end-to-end?"

*"Not with a formal measurement on real hardware — that's a FYP 2 validation task. But I can break down the budget and show it's achievable. YOLOv11 inference on CPU is roughly 500ms to 1 second per frame. Curvature computation and colour analysis are both under 100 milliseconds — they're NumPy operations over a binary mask. ROS 2 message passing adds about 0.5 to 2 seconds. MoveIt 2 planning adds 1 to 3 seconds. Robot arm motion at safe student prototype speeds accounts for 5 to 10 seconds. Even at the high end of each estimate, the total is comfortably under 15 seconds.*

*The arm motion is the dominant cost, and it's a hardware constraint — not a software problem. Once FYP 2 has the physical setup running, formal profiling will be done and the NFR will be formally validated."*

---

### Q: "Your robot claims are all based on Gazebo simulation. The sim-to-real gap is well documented. How do you know any of this will work on real hardware?"

*"I'd frame what simulation validates and what it doesn't. What the Gazebo simulation does validate: the ROS 2 node graph is correct, the MoveIt 2 planning interface works, the topic and service contracts between nodes are correct, and the grade-to-bin routing logic behaves as expected. Those are software architecture claims, and simulation verifies them reliably.*

*What simulation cannot validate: joint friction behaviour, actual sensor noise from the Astra camera, gripper contact forces, and hand-eye calibration accuracy on the physical arm. Those require the real hardware, which is why they're explicitly listed as FYP 2 tasks.*

*The motion planning algorithm — RRTConnect via OMPL — is hardware-agnostic. What will change robot-to-robot is tuning: PID gains, collision safety margins, velocity limits. The algorithm stays the same. Simulation proves the architecture works; hardware integration tunes the parameters."*

---

## QUICK-REFERENCE CHEAT SHEET

| Attack | One-liner |
|---|---|
| Why Waterfall not Agile? | "Requirements are fixed by FFV-26. Each phase depends on the previous. I iterate within phases, not across exit gates." |
| Waterfall but you revisited modules? | "Within-phase iteration is normal engineering. Cross-phase backtracking is what Waterfall prevents — and that's where the cascade cost is too high." |
| Why not CNN end-to-end? | "DL for perception, classical CV for measurement. The standard specifies numbers, not labels — and the pipeline generates labelled data to train an ML model later." |
| Why YOLO not Mask R-CNN? | "mAP 0.953 on my data. Mask R-CNN is 25× slower — violates my 15-second NFR before I start." |
| 1,400 images too small? | "Transfer learning + heavy augmentation + 0.953 on a held-out test split. The result proves generalisation." |
| Why RMS not polynomial/Menger? | "Standard asks for a global ratio, not a curvature profile. Kashyap 2022 confirms RMS p<0.001." |
| Why that derived metric? Is it justified? | "FFV-26 specifies mm deviation over 10cm — a deflection ratio, not point curvature. RMS/chord operationalises that directly. Mathematical curvature (kappa) answers where the bend is; RMS answers how much overall — which is what the standard asks." |
| Jagged mask corrupts RMS? | "10 noisy pixels in 300-point spine → +2% RMS change. If closing isn't enough, Savitzky-Golay on the spine is a one-line fix." |
| Why HSV not CIELAB? | "70° hue separation. Nuraini needed two colour spaces for stages only 10–20° apart. My task is much simpler." |
| How to calibrate HSV? | "Grey reference card at startup for white-balance normalisation. Threshold refinement on 50–100 real cucumbers in FYP 2." |
| Why OBB not classifier? | "Classifier gives a label. Standard specifies centimetres. A label has no path to centimetres." |
| Why OBB not segmentation? | "Standard specifies cm and cm². OBB major axis gives cm directly at lower compute cost. Segmentation adds weight with no benefit." |
| You contradicted yourself (switch)? | "Original design imported colour thresholds into the defect clause. FFV-26's defect clause specifies cm, not %. The switch corrects a unit error, not the methodology." |
| Defect model is a stub? | "Architecture complete and verified. Model weights deferred for annotation quality — FYP 2 deliverable." |
| Can it scale to other species? | "Architecture is species-agnostic. Swap segmentation weights, recalibrate thresholds. No re-engineering needed." |
| 15 s is commercially slow? | "Proof-of-concept. Grading accuracy and throughput are decoupled. Throughput is a hardware replacement problem." |
| Only simulated robot? | "Simulation validates logic. Three physical challenges — hand-eye calibration, gripper tuning, IR depth noise — are named and scoped to FYP 2." |
| Thresholds not validated? | "Geometrically derived from FFV-26. Calibration against human-graded samples is the FYP 2 milestone." |
| Grading accuracy unmeasured? | "Proof-of-concept scope. mAP 0.953 segmentation is the critical upstream proxy. Full evaluation is FYP 2." |
| Nuraini extracted features + classifier, why not you? | "Nuraini's goal was a category. My standard requires a percentage. A classifier outputs a label — no path to '7.3% yellowing.' I measure directly." |
| Why not colour spaces for defects? | "Scars have no colour signature — same green as healthy skin. Colour blobs don't give instance dimensions. OBB detects the pattern and gives cm directly." |
| How do defects appear in colour analysis? | "They don't contaminate it. Brown rots fall outside both green and yellow HSV ranges. Scars register as green. The two modules are independent overlays." |
| Why only YOLO? | "Consistency — one framework for both tasks. Evidence — Liu et al. 2025 validated YOLOv11 on cucumbers specifically. YOLO-seg and YOLO-obb cover both needs." |
| Single annotator bias? | "Low-ambiguity task — cucumber vs background is unambiguous. 0.953 on held-out test proves label consistency. Inter-annotator study is FYP 2." |
| Train/val/test split? | "70/20/10 split. Test set held out completely. 0.953 mAP is from the test set, not validation. Augmentation on training only." |
| 3% threshold, standard says 10%? | "Standard specifies max deviation. My metric is RMS, which is ~73% of max deviation for a parabolic curve. 3% RMS is conservative — stricter than the equivalent of the standard's limit." |
| 5%/20% vs standard's 10%/33%? | "Camera only sees one face — visible 5% approximates total 10% once the underside is included. Conservative = food-safe direction." |
| Only one side of cucumber visible? | "FFV-26 visual inspection is also single-pass. Colour thresholds already compensate. Conveyor flip or second camera in FYP 2." |
| Pixel-to-mm conversion unspecified? | "One-time calibration at setup with a reference card. Fixed working distance means fixed ratio. ~4% error from cucumber height variation — acceptable for FYP 1." |
| No size grading? | "Scoped out of FYP 1. Infrastructure already exists — mask major axis + calibration factor gives length. FYP 2 addition." |
| 15s NFR not measured? | "Budget decomposed: ~1s vision + ~2s ROS 2 + ~3s MoveIt + ~7s arm motion. Under 15s even at high estimates. Formal profiling is FYP 2." |
| Sim-to-real gap? | "Simulation validates software architecture, not physical performance. Hardware-specific tuning (PID, collision margins) is a named FYP 2 task." |

---

*Extended mathematical derivations, worked examples, and literature-specific arguments are in `docs/Viva_Defense/`.*
