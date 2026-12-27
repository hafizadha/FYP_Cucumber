from __future__ import annotations

import cv2
import numpy as np


def decode(data: bytes, flags: int = cv2.IMREAD_UNCHANGED) -> np.ndarray | None:
    buffer = np.frombuffer(data, dtype=np.uint8)
    return cv2.imdecode(buffer, flags)


def encode_png(image: np.ndarray) -> bytes | None:
    ok, buffer = cv2.imencode(".png", image)
    return buffer.tobytes() if ok else None


def roi_from_mask(bgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
    bgra = cv2.cvtColor(np.ascontiguousarray(bgr), cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = np.asarray(mask, dtype=np.uint8) * 255
    return bgra


def with_alpha(image_bgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
    image = np.ascontiguousarray(image_bgr)
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    bgra = cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2BGRA)
    bgra[:, :, 3] = np.asarray(mask, dtype=np.uint8) * 255
    return bgra


def masked_bgr(roi_bgra: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    roi = np.ascontiguousarray(roi_bgra)
    mask = roi[:, :, 3] > 0
    bgr = np.ascontiguousarray(roi[:, :, :3])
    masked = bgr.copy()
    masked[~mask] = 0
    return masked, mask


def is_masked_roi(data: bytes) -> bool:
    roi = decode(data, cv2.IMREAD_UNCHANGED)
    if roi is None or roi.ndim != 3 or roi.shape[2] != 4:
        return False
    return bool(np.any(roi[:, :, 3]))
