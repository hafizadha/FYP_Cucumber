"""Mask post-processing helpers.

Keeps only the largest connected component and fills interior holes so small
model artefacts (floating fragments, spurs) do not distort downstream analysis,
especially curvature skeletonisation.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import binary_fill_holes
from skimage.measure import label


def clean_mask(mask: np.ndarray) -> np.ndarray:

    # Keep only the largest connected component and fill interior holes so small
    mask = np.asarray(mask, dtype=bool)
    if not mask.any():
        return mask

    labels, n = label(mask, connectivity=2, return_num=True)
    if n == 0:
        return mask

    counts = np.bincount(labels.ravel())
    largest_label = int(counts[1:].argmax()) + 1
    largest = labels == largest_label

    return binary_fill_holes(largest).astype(bool)
