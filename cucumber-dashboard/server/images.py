from __future__ import annotations

import cv2
import numpy as np


def decode(imageBytes: bytes, flags: int = cv2.IMREAD_UNCHANGED) -> np.ndarray | None:
    buffer = np.frombuffer(imageBytes, dtype=np.uint8)
    return cv2.imdecode(buffer, flags)


def encodePng(image: np.ndarray) -> bytes | None:
    encodedSuccessfully, buffer = cv2.imencode(".png", image)
    return buffer.tobytes() if encodedSuccessfully else None


def createMaskedRegion(colorImage: np.ndarray, mask: np.ndarray) -> np.ndarray:
    imageWithAlpha = cv2.cvtColor(np.ascontiguousarray(colorImage), cv2.COLOR_BGR2BGRA)
    imageWithAlpha[:, :, 3] = np.asarray(mask, dtype=np.uint8) * 255
    return imageWithAlpha


def addAlphaMask(imageBgr: np.ndarray, mask: np.ndarray) -> np.ndarray:
    image = np.ascontiguousarray(imageBgr)
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    imageWithAlpha = cv2.cvtColor(image[:, :, :3], cv2.COLOR_BGR2BGRA)
    imageWithAlpha[:, :, 3] = np.asarray(mask, dtype=np.uint8) * 255
    return imageWithAlpha


def extractMaskedColor(maskedRegionBgra: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    maskedRegion = np.ascontiguousarray(maskedRegionBgra)
    mask = maskedRegion[:, :, 3] > 0
    colorImage = np.ascontiguousarray(maskedRegion[:, :, :3])
    masked = colorImage.copy()
    masked[~mask] = 0
    return masked, mask


def isMaskedRoi(imageBytes: bytes) -> bool:
    maskedRegion = decode(imageBytes, cv2.IMREAD_UNCHANGED)
    if maskedRegion is None or maskedRegion.ndim != 3 or maskedRegion.shape[2] != 4:
        return False
    return bool(np.any(maskedRegion[:, :, 3]))
