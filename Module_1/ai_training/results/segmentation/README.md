# Module 1 segmentation results

## Training validation

These metrics are stored in the two submitted Ultralytics YOLO11s-seg checkpoints. Precision, recall, and average precision are shown on a 0–1 scale. The matching epoch was identified by comparing the checkpoint metrics with the embedded per-epoch history.

| Model | Epochs recorded | Matching epoch | Mask precision | Mask recall | Mask mAP50 | Mask mAP50–95 | Box mAP50 | Box mAP50–95 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Whole cucumber | 250 | 227 | 0.94073 | 0.90858 | 0.95542 | 0.86295 | 0.94980 | 0.85043 |
| Defects (rot and scars) | 93 | 53 | 0.76623 | 0.72417 | 0.78702 | 0.52332 | 0.78535 | 0.57096 |

| Model | Training curves | Per-epoch metrics | Checkpoint metadata |
|---|---|---|---|
| Whole cucumber | [PNG](cucumber/training/training_curves.png) | [CSV](cucumber/training/epoch_metrics.csv) | [JSON](cucumber/training/checkpoint_metrics.json) |
| Defects | [PNG](defects/training/training_curves.png) | [CSV](defects/training/epoch_metrics.csv) | [JSON](defects/training/checkpoint_metrics.json) |

Both checkpoints record a training image size of 1024 pixels and a batch size of 8. The current whole-cucumber training script specifies 960 pixels for a new run. The checkpoint metadata records the settings used for the archived results.

## Standalone defect validation

The table transcribes the original precision–recall plot legends to three decimal places. Aggregate columns are mAP at IoU 0.50. The rot and scars columns are per-class mask AP at the same IoU.

| Run | Box mAP50 | Mask mAP50 | Rot mask AP50 | Scars mask AP50 | Artifacts |
|---|---:|---:|---:|---:|---|
| `val-5` | 0.799 | 0.813 | 0.902 | 0.724 | [Box PR](defects/validation/val-5/BoxPR_curve.png) · [Mask PR](defects/validation/val-5/MaskPR_curve.png) · [Confusion matrix](defects/validation/val-5/confusion_matrix.png) |
| `val-6` | 0.795 | 0.802 | 0.897 | 0.707 | [Box PR](defects/validation/val-6/BoxPR_curve.png) · [Mask PR](defects/validation/val-6/MaskPR_curve.png) · [Confusion matrix](defects/validation/val-6/confusion_matrix.png) |

Each full run folder also contains confidence curves, a normalized confusion matrix, example labels and predictions, and the original prediction JSON. The local `val-3` and `val-4` folders contained [label and prediction batches for `val-3`](defects/validation/val-3/) and [for `val-4`](defects/validation/val-4/), with no numeric summaries.

`val-6` is byte-identical to the run previously tracked at `training_scripts/runs/segment/val`. The archive keeps one copy in this results folder. All four numbered run folders were found under the workspace's `runs/segment/` directory. Their exact checkpoint, dataset split, and evaluation arguments were unavailable. The [defect evaluation script](../../training_scripts/defects_test.py) currently requests the test split, but the archived run files do not establish which split they used.

No standalone whole-cucumber evaluation artifacts were found locally. Use the training-validation table for its recovered metrics. The branch also contains a [whole-cucumber evaluation script](../../training_scripts/cucumber_seg_test.py) for a separate test-split run.
