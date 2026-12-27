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

from .images import encode_png, masked_bgr, roi_from_mask, with_alpha


class InferenceError(RuntimeError):
    pass


class InferenceUnavailable(InferenceError):
    pass


class NoCucumberDetected(InferenceError):
    pass


class CucumberInferencer:
    def __init__(self, fyp_root: Path) -> None:
        self.fyp_root = Path(fyp_root)
        self._lock = threading.RLock()
        self._loaded = False

    def available(self) -> bool:
        module1 = self.fyp_root / "Module_1" / "scripts"
        return module1.is_dir() and (self.fyp_root / "models").is_dir()

    def infer(
        self, image_bytes: bytes
    ) -> list[tuple[dict, dict[str, tuple[bytes, str]]]]:
        with self._lock:
            self._ensure_loaded()
            image = cv2.imdecode(
                np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR
            )
            if image is None:
                raise InferenceError("Could not decode the uploaded image.")

            result = self._cuke_model.predict(
                source=image,
                imgsz=self._cfg.inference.imgsz,
                conf=self._cfg.inference.conf,
                iou=self._cfg.inference.iou,
                retina_masks=self._cfg.inference.retina_masks,
                verbose=False,
            )[0]
            detections = self._sv.Detections.from_ultralytics(result)
            if len(detections) == 0 or detections.mask is None:
                raise NoCucumberDetected("No cucumber was detected in the image.")

            timestamp = datetime.now(timezone.utc).isoformat()
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            output: list[tuple[dict, dict[str, tuple[bytes, str]]]] = []

            for index in range(len(detections)):
                xyxy = detections.xyxy[index]
                confidence = float(detections.confidence[index])
                crop_bgr = self._sv.crop_image(image=image, xyxy=xyxy)
                crop_mask = self._clean_mask(
                    self._sv.crop_image(
                        image=detections.mask[index].astype(np.uint8), xyxy=xyxy
                    ).astype(bool)
                )
                roi_bgra = roi_from_mask(crop_bgr, crop_mask)
                fields, images = self._analyze_roi_locked(
                    roi_bgra, confidence
                )
                record = {
                    "id": f"upload_{stamp}_{uuid4().hex[:6]}",
                    "timestamp": timestamp,
                    "images": {},
                    **fields,
                }
                output.append((record, images))

            return output

    def render_roi(
        self, roi_bgra: np.ndarray, confidence: float = 1.0
    ) -> tuple[dict, dict[str, tuple[bytes, str]]]:
        with self._lock:
            self._ensure_loaded()
            return self._analyze_roi_locked(
                np.ascontiguousarray(roi_bgra), float(confidence)
            )

    def _analyze_roi_locked(
        self, roi_bgra: np.ndarray, confidence: float
    ) -> tuple[dict, dict[str, tuple[bytes, str]]]:
        masked, mask = masked_bgr(roi_bgra)

        curvature_metrics = None
        try:
            curvature_metrics = self._curvature.analyze_mask(
                mask, roi_bgr=masked
            )
            ratio = float(curvature_metrics.ratio)
            curvature = {
                "ratio": ratio,
                "category": str(curvature_metrics.category),
                "spineLengthPx": float(curvature_metrics.spine_length),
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
            colour_raw = self._colour.grade_cucumber(
                np.ascontiguousarray(roi_bgra)
            )
            colour = {
                "grade": str(colour_raw["grade"]),
                "greenPct": float(colour_raw["green_pct"]),
                "yellowPct": float(colour_raw["yellow_pct"]),
                "glarePct": float(colour_raw["glare_pct"]),
            }
        except Exception:
            colour = {
                "grade": "UNKNOWN",
                "greenPct": 0.0,
                "yellowPct": 0.0,
                "glarePct": 0.0,
            }

        try:
            defects_raw = self._defects.analyze_defects(
                masked,
                mask,
                self._defect_model,
                include_vis=True,
            )
            defects = {
                "category": str(defects_raw["category"]),
                "rotPct": float(defects_raw["rot_pct"]),
                "scarPct": float(defects_raw["scar_pct"]),
            }
        except Exception:
            defects_raw = {}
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
        roi_png = encode_png(roi_bgra)
        if roi_png:
            images["roi"] = (roi_png, "image/png")

        try:
            overlay = self._colour.color_zone_overlay_bgr(
                np.ascontiguousarray(roi_bgra), self._cfg
            )
            overlay_png = encode_png(with_alpha(overlay, mask))
            if overlay_png:
                images["colorOverlay"] = (overlay_png, "image/png")
        except Exception:
            pass

        curvature_png = self._render_curvature(curvature_metrics, masked)
        if curvature_png:
            images["curvatureOverlay"] = (curvature_png, "image/png")

        if defects["category"] != "NONE":
            defect_vis = defects_raw.get("vis")
            if defect_vis is not None:
                defect_png = encode_png(
                    with_alpha(np.asarray(defect_vis), mask)
                )
                if defect_png:
                    images["defects"] = (defect_png, "image/png")

        fields = {
            "grade": str(grade),
            "confidence": confidence,
            "flags": list(flags),
            "curvature": curvature,
            "colour": colour,
            "defects": defects,
        }
        return fields, images

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        module1 = self.fyp_root / "Module_1" / "scripts"
        if not module1.is_dir():
            raise InferenceUnavailable(
                f"FYP Module_1 scripts not found under {self.fyp_root}."
            )
        if str(module1) not in sys.path:
            sys.path.insert(0, str(module1))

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
        except Exception as exc:
            raise InferenceUnavailable(
                f"Could not load the Module_1 analysis stack: {exc}"
            ) from exc

        cfg = config.load_config()

        self._cfg = cfg
        self._sv = sv
        self._colour = colour
        self._curvature = curvature
        self._defects = defects
        self._grading = grading
        self._clean_mask = masks.clean_mask
        self._cuke_model = YOLO(str(cfg.paths.cucumber_seg))
        self._defect_model = defects.get_defect_model(cfg)
        self._loaded = True

    def _render_curvature(
        self, metrics, masked_bgr: np.ndarray
    ) -> bytes | None:
        if metrics is None:
            return None
        figure = None
        try:
            import matplotlib.pyplot as plt

            figure = self._curvature.plot_curvature_summary(
                metrics, original=masked_bgr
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
