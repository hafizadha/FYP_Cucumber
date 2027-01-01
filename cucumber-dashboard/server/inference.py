from __future__ import annotations

import importlib
import io
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np

from .images import encodePng, extractMaskedColor, createMaskedRegion, addAlphaMask


class InferenceError(RuntimeError):
    pass


class InferenceUnavailable(InferenceError):
    pass


class NoCucumberDetected(InferenceError):
    pass


class CucumberInferencer:
    def __init__(self, projectRoot: Path) -> None:
        self.projectRoot = Path(projectRoot)
        self._lock = threading.RLock()
        self._loaded = False

    def available(self) -> bool:
        moduleScriptsPath = self.projectRoot / "Module_1" / "scripts"
        return moduleScriptsPath.is_dir() and (self.projectRoot / "models").is_dir()

    def infer(
        self, imageBytes: bytes
    ) -> list[tuple[dict, dict[str, tuple[bytes, str]]]]:
        with self._lock:
            self._ensureLoaded()
            image = cv2.imdecode(
                np.frombuffer(imageBytes, dtype=np.uint8), cv2.IMREAD_COLOR
            )
            if image is None:
                raise InferenceError("Could not decode the uploaded image.")

            result = self._cucumberModel.predict(
                source=image,
                imgsz=self._gradingConfig.inference.imgsz,
                conf=self._gradingConfig.inference.conf,
                iou=self._gradingConfig.inference.iou,
                retina_masks=self._gradingConfig.inference.retina_masks,
                verbose=False,
            )[0]
            detections = self._supervision.Detections.from_ultralytics(result)
            if len(detections) == 0 or detections.mask is None:
                raise NoCucumberDetected("No cucumber was detected in the image.")

            timestamp = datetime.now(timezone.utc).isoformat()
            uploadTimestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            inferenceResults: list[tuple[dict, dict[str, tuple[bytes, str]]]] = []

            for index in range(len(detections)):
                boundingBox = detections.xyxy[index]
                confidence = float(detections.confidence[index])
                cropBgr = self._supervision.crop_image(image=image, xyxy=boundingBox)
                cropMask = self._cleanMask(
                    self._supervision.crop_image(
                        image=detections.mask[index].astype(np.uint8), xyxy=boundingBox
                    ).astype(bool)
                )
                maskedRegionBgra = createMaskedRegion(cropBgr, cropMask)
                fields, images = self._analyzeRoiLocked(
                    maskedRegionBgra, confidence
                )
                record = {
                    "id": f"upload_{uploadTimestamp}_{uuid4().hex[:6]}",
                    "timestamp": timestamp,
                    "images": {},
                    **fields,
                }
                inferenceResults.append((record, images))

            return inferenceResults

    def renderRoi(
        self, maskedRegionBgra: np.ndarray, confidence: float = 1.0
    ) -> tuple[dict, dict[str, tuple[bytes, str]]]:
        with self._lock:
            self._ensureLoaded()
            return self._analyzeRoiLocked(
                np.ascontiguousarray(maskedRegionBgra), float(confidence)
            )

    def _analyzeRoiLocked(
        self, maskedRegionBgra: np.ndarray, confidence: float
    ) -> tuple[dict, dict[str, tuple[bytes, str]]]:
        masked, mask = extractMaskedColor(maskedRegionBgra)

        curvatureMetrics = None
        try:
            curvatureMetrics = self._curvature.analyze_mask(
                mask, roi_bgr=masked
            )
            ratio = float(curvatureMetrics.ratio)
            curvature = {
                "ratio": ratio,
                "category": str(curvatureMetrics.category),
                "spineLengthPx": float(curvatureMetrics.spine_length),
                "straightness": max(0.0, min(1.0, 1.0 - ratio)),
            }
        except Exception:
            curvature = {
                "ratio": 0.0,
                "category": "UNKNOWN",
                "spineLengthPx": 0.0,
                "straightness": 0.0,
            }

        try:
            colourRaw = self._colour.grade_cucumber(
                np.ascontiguousarray(maskedRegionBgra)
            )
            colour = {
                "grade": str(colourRaw["grade"]),
                "greenPct": float(colourRaw["green_pct"]),
                "yellowPct": float(colourRaw["yellow_pct"]),
                "glarePct": float(colourRaw["glare_pct"]),
            }
        except Exception:
            colour = {
                "grade": "UNKNOWN",
                "greenPct": 0.0,
                "yellowPct": 0.0,
                "glarePct": 0.0,
            }

        try:
            defectsRaw = self._defects.analyze_defects(
                masked,
                mask,
                self._defectModel,
                include_vis=True,
            )
            defects = {
                "category": str(defectsRaw["category"]),
                "rotPct": float(defectsRaw["rot_pct"]),
                "scarPct": float(defectsRaw["scar_pct"]),
            }
        except Exception:
            defectsRaw = {}
            defects = {
                "category": "UNKNOWN",
                "rotPct": 0.0,
                "scarPct": 0.0,
            }

        try:
            grade, flags = self._grading.assign_grade(
                curvature["category"],
                colour["grade"],
                defects["category"],
                confidence,
            )
        except Exception:
            grade, flags = "C", ["incomplete_analysis"]

        images: dict[str, tuple[bytes, str]] = {}
        roiPng = encodePng(maskedRegionBgra)
        if roiPng:
            images["roi"] = (roiPng, "image/png")

        try:
            overlay = self._colour.color_zone_overlay_bgr(
                np.ascontiguousarray(maskedRegionBgra), self._gradingConfig
            )
            overlayPng = encodePng(addAlphaMask(overlay, mask))
            if overlayPng:
                images["colorOverlay"] = (overlayPng, "image/png")
        except Exception:
            pass

        curvaturePng = self._renderCurvature(curvatureMetrics, masked)
        if curvaturePng:
            images["curvatureOverlay"] = (curvaturePng, "image/png")

        defectVis = defectsRaw.get("vis")
        if defectVis is not None:
            defectPng = encodePng(addAlphaMask(np.asarray(defectVis), mask))
            if defectPng:
                images["defects"] = (defectPng, "image/png")

        fields = {
            "grade": str(grade),
            "confidence": confidence,
            "flags": list(flags),
            "curvature": curvature,
            "colour": colour,
            "defects": defects,
        }
        return fields, images

    def _ensureLoaded(self) -> None:
        if self._loaded:
            return
        moduleScriptsPath = self.projectRoot / "Module_1" / "scripts"
        if not moduleScriptsPath.is_dir():
            raise InferenceUnavailable(
                f"FYP Module_1 scripts not found under {self.projectRoot}."
            )
        if str(moduleScriptsPath) not in sys.path:
            sys.path.insert(0, str(moduleScriptsPath))

        try:
            import matplotlib

            matplotlib.use("Agg")
            import supervision as sv
            from ultralytics import YOLO

            config = importlib.import_module("config")
            colour = importlib.import_module("color_analysis")
            curvature = importlib.import_module("curvature_analysis")
            defects = importlib.import_module("defect_analysis")
            grading = importlib.import_module("grading")
            masks = importlib.import_module("mask_utils")
        except Exception as error:
            raise InferenceUnavailable(
                f"Could not load the Module_1 analysis stack: {error}"
            ) from error

        gradingConfig = config.load_config()

        self._gradingConfig = gradingConfig
        self._supervision = sv
        self._colour = colour
        self._curvature = curvature
        self._defects = defects
        self._grading = grading
        self._cleanMask = masks.clean_mask
        self._cucumberModel = YOLO(str(gradingConfig.paths.cucumber_seg))
        self._defectModel = defects.get_defect_model(gradingConfig)
        self._loaded = True

    def _renderCurvature(
        self, metrics, maskedBgr: np.ndarray
    ) -> bytes | None:
        if metrics is None:
            return None
        figure = None
        try:
            import matplotlib.pyplot as plt

            figure = self._curvature.plot_curvature_summary(
                metrics, original=maskedBgr
            )
            buffer = io.BytesIO()
            figure.savefig(
                buffer, format="png", dpi=150, bbox_inches="tight"
            )
            plt.close(figure)
            return buffer.getvalue()
        except Exception:
            if figure is not None:
                try:
                    import matplotlib.pyplot as plt

                    plt.close(figure)
                except Exception:
                    pass
            return None
