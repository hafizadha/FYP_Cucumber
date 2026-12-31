"""Keep the largest part of a cucumber mask and fill holes inside it."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import binary_fill_holes
from skimage.measure import label


def clean_mask(mask: np.ndarray) -> np.ndarray:
    mask = np.asarray(mask, dtype=bool)
    if not mask.any():
        return mask

    labels, n = label(mask, connectivity=2, return_num=True)
    if n == 0:
        return mask

    # Label zero is background. Only compare the foreground components.
    counts = np.bincount(labels.ravel())
    largest_label = int(counts[1:].argmax()) + 1
    largest = labels == largest_label

    return binary_fill_holes(largest).astype(bool)
