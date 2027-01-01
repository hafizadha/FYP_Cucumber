#!/usr/bin/env python3
"""Wait for a stable cucumber, then run the shared Module 1 analysis.

Publish curvature, colour, defects, and the final grade. Attach a recent
base-frame depth point when available; otherwise add the no_grasp flag."""
from __future__ import annotations

import math
import time
from io import BytesIO

import cv2
import numpy as np
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool

from cucumber_msgs.msg import (
    ColourResult,
    CucumberDetection,
    CurvatureResult,
    DefectResult,
    Depth3DResult,
    GradeResult,
)

from cucumber_perception.module1 import ensureModule1OnPath
from cucumber_perception.stability import StabilityGate


def _asUint8(sequence) -> np.ndarray:
    """Zero-copy view of a uint8[] message field (falls back to a copy)."""
    try:
        return np.frombuffer(sequence, dtype=np.uint8)
    except TypeError:
        return np.asarray(sequence, dtype=np.uint8)


class CucumberAnalysisNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_analysis_node")

        declare = self.declare_parameter
        self._detectionsTopic = declare("detections_topic", "/cucumber/detections").value
        self._depthResultTopic = declare("depth_result_topic", "/cucumber/depth_result").value
        # Never send stale or camera-frame points as robot grasp targets.
        self._graspMaxAgeS = float(declare("grasp_max_age_s", 0.5).value)
        self._graspFrame = str(declare("grasp_frame", "base_link").value)
        self._scanEnableTopic = declare("scan_enable_topic", "/cucumber/scan_enable").value
        settleFrames = int(declare("settle_frames", 5).value)
        centroidTolerance = float(declare("settle_eps_centroid_px", 5.0).value)
        areaTolerance = float(declare("settle_eps_area_frac", 0.05).value)
        timeoutS = float(declare("settle_timeout_s", 3.0).value)
        # Allow gaps between YOLO detections without resetting the settle counter.
        self._detectionLostS = float(declare("detection_lost_s", 0.8).value)
        self._rearmGapS = float(declare("rearm_gap_s", 1.0).value)
        loadDefectModel = bool(declare("load_defect_model", True).value)
        timerRate = float(declare("timer_rate_hz", 10.0).value)
        if timerRate <= 0.0:
            timerRate = 10.0

        self._publishImages = bool(declare("publish_grade_images", True).value)

        self.gate = StabilityGate(
            requiredFrames=settleFrames,
            epsCentroidPx=centroidTolerance,
            epsAreaFrac=areaTolerance,
            timeoutS=timeoutS,
        )

        # Missing optional Module 1 dependencies produce UNKNOWN criteria.
        ensureModule1OnPath()

        # Set the headless plotting backend before importing curvature_analysis.
        try:
            import matplotlib

            matplotlib.use("Agg")
        except Exception:  # noqa: BLE001
            pass

        self._assignGrade = self._importAttr("grading", "assign_grade")
        self._gradeCucumber = self._importAttr("color_analysis", "grade_cucumber")
        self._analyzeMask = self._importAttr("curvature_analysis", "analyze_mask")
        self._plotCurvatureSummary = self._importAttr(
            "curvature_analysis", "plot_curvature_summary"
        )
        self._colorOverlay = self._importAttr(
            "color_analysis", "color_zone_overlay_bgr"
        )

        if self._assignGrade is None:
            raise RuntimeError(
                "Module 1 grading.py could not be imported; check Module_1/."
            )

        self._analyzeDefects = None
        self._defectModel = None
        if loadDefectModel:
            self._loadDefectModel()

        # State
        self._latched = False
        self.lastDetection = 0.0
        # Freshest depth result: dict(x, y, z, tilt, frame, t).
        self._lastDepth: dict | None = None
        # Scan latch mirrored from sort_controller.
        self.scanEnabled = True

        # ROS I/O
        self._curvaturePublisher = self.create_publisher(
            CurvatureResult, "/cucumber/curvature_result", 10
        )
        self._colorPublisher = self.create_publisher(
            ColourResult, "/cucumber/colour_result", 10
        )
        self._defectPub = self.create_publisher(
            DefectResult, "/cucumber/defect_result", 10
        )
        self._gradePublisher = self.create_publisher(
            GradeResult, "/cucumber/grade_result", 10
        )
        self._subscription = self.create_subscription(
            CucumberDetection, self._detectionsTopic, self.onDetection, 10
        )
        self._depthSub = self.create_subscription(
            Depth3DResult, self._depthResultTopic, self._onDepthResult, 10
        )
        # Ignore detections while the arm is sorting.
        self._scanSub = self.create_subscription(
            Bool, self._scanEnableTopic, self.onScanEnable, 10
        )
        self.create_timer(1.0 / timerRate, self._onTimer)

        self.get_logger().info(
            "Analysis ready: settle_frames=%d eps_centroid=%.1fpx "
            "eps_area=%.3f timeout=%.1fs (topic %s)"
            % (
                settleFrames,
                centroidTolerance,
                areaTolerance,
                timeoutS,
                self._detectionsTopic,
            )
        )

    # Detection stream

    def onDetection(self, message: CucumberDetection) -> None:
        now = time.monotonic()
        self.lastDetection = now

        if not self.scanEnabled or self._latched:
            return

        parsed = self.parse(message)
        if parsed is None:
            self.get_logger().debug("Detection unparsable; settle counter reset.")
            self.gate.reset()
            return

        centroid, area, regionOfInterest = parsed
        settled = self.gate.update(centroid, area, now)
        self.get_logger().debug(
            f"det area={area} centroid=({centroid[0]:.1f},{centroid[1]:.1f}) "
            f"roi={'yes' if regionOfInterest is not None else 'no'} "
            f"settle={self.gate.count}/{self.gate.requiredFrames} settled={settled}"
        )
        if not settled:
            return

        self.runAnalysis(message, regionOfInterest)
        self.gate.reset()
        self._latched = True  # wait for the cucumber to leave before re-grading

    def _onDepthResult(self, message: Depth3DResult) -> None:
        self._lastDepth = {
            "x": float(message.centroid_xyz.x),
            "y": float(message.centroid_xyz.y),
            "z": float(message.centroid_xyz.z),
            "tilt": float(message.tilt_angle_rad),
            "frame": message.header.frame_id,
            "t": time.monotonic(),
        }

    def onScanEnable(self, message: Bool) -> None:
        enabled = bool(message.data)
        if enabled == self.scanEnabled:
            return
        self.scanEnabled = enabled
        if not enabled:
            # Perception paused for a sort: drop settle/latch state so the next
            # cucumber starts clean.
            self.gate.reset()
            self._latched = False
        self.get_logger().info(
            f"Scan {'enabled' if enabled else 'disabled'}."
        )

    def _freshGrasp(self) -> dict | None:
        """Latest depth result if it is recent enough to be the grasp target."""
        depthResult = self._lastDepth
        if depthResult is None or (time.monotonic() - depthResult["t"]) > self._graspMaxAgeS:
            return None
        # Only accept a point in the arm frame.
        if self._graspFrame and depthResult["frame"] != self._graspFrame:
            return None
        # Guard against an all-zero (unresolved) base-frame point.
        if abs(depthResult["x"]) < 1e-9 and abs(depthResult["y"]) < 1e-9 and abs(depthResult["z"]) < 1e-9:
            return None
        return depthResult

    def _onTimer(self) -> None:
        now = time.monotonic()
        secondsSinceDetection = now - self.lastDetection

        if not self._latched and self.gate.tracking and secondsSinceDetection > self._detectionLostS:
            # Detection lost while settling → counter resets.
            self.gate.reset()
            self.get_logger().debug("Detection lost; settle counter reset.")

        if self._latched and secondsSinceDetection > self._rearmGapS:
            self._latched = False
            self.gate.reset()
            self.get_logger().info("Re-armed; waiting for the next cucumber.")

    def _loadDefectModel(self) -> None:
        self._analyzeDefects = self._importAttr("defect_analysis", "analyze_defects")
        if self._analyzeDefects is None:
            return

        loadModel = self._importAttr("defect_analysis", "get_defect_model")
        if loadModel is None:
            return

        try:
            self._defectModel = loadModel()
            self.get_logger().info("Defect segmentation model loaded.")
        except Exception as error:  # noqa: BLE001
            self.get_logger().warn(
                f"Defect model unavailable ({error}); defects set UNKNOWN."
            )

    # Helpers

    def _importAttr(self, module: str, attributeName: str):
        """Import ``attr`` from a Module 1 module, warning (and returning None)
        if the module or one of its optional dependencies is unavailable."""
        try:
            importedModule = __import__(module)
            return getattr(importedModule, attributeName)
        except Exception as error:  # noqa: BLE001
            self.get_logger().warn(
                f"Could not import {module}.{attributeName} ({error}); "
                "this criterion will be reported as UNKNOWN."
            )
            return None

    def parse(self, message: CucumberDetection):
        """Return ``(centroid, area, roi_bgra)`` or ``None`` if unusable."""
        imageWidth, imageHeight = int(message.image_width), int(message.image_height)
        if imageWidth <= 0 or imageHeight <= 0:
            return None
        area = int(message.mask_area)
        if area <= 0:
            return None
        centroid = (float(message.centroid_x), float(message.centroid_y))

        regionOfInterest = None
        roiWidth, roiHeight = int(message.roi_width), int(message.roi_height)
        if roiWidth > 0 and roiHeight > 0:
            roiBytes = _asUint8(message.roi_bgra)
            if roiBytes.size == roiWidth * roiHeight * 4:
                regionOfInterest = roiBytes.reshape(roiHeight, roiWidth, 4).copy()

        return centroid, area, regionOfInterest

    def runAnalysis(self, message: CucumberDetection, regionOfInterest: np.ndarray | None) -> None:
        if regionOfInterest is None:
            self.get_logger().warn(
                "Settled detection carried no ROI (publish_roi=false?); skipping."
            )
            return

        header = message.header
        confidence = float(message.confidence)
        roiBgra = np.ascontiguousarray(regionOfInterest)
        roiBgr = np.ascontiguousarray(roiBgra[:, :, :3])
        cropMask = roiBgra[:, :, 3] > 0
        roiMaskedBgr = roiBgr.copy()
        roiMaskedBgr[~cropMask] = 0

        curvatureMetrics = None
        curvatureCategory = "UNKNOWN"
        curvatureRatio = math.nan
        spineLength = math.nan
        if self._analyzeMask is None:
            self.get_logger().warn("Curvature analysis unavailable; set UNKNOWN.")
        else:
            try:
                curvatureMetrics = self._analyzeMask(
                    cropMask, roi_bgr=roiMaskedBgr
                )
                curvatureCategory = curvatureMetrics.category
                curvatureRatio = float(curvatureMetrics.ratio)
                spineLength = float(curvatureMetrics.spine_length)
            except Exception as error:  # noqa: BLE001
                self.get_logger().warn(f"Curvature analysis failed: {error}")

        colorGrade = "UNKNOWN"
        greenPct = yellowPct = glarePct = math.nan
        if self._gradeCucumber is None:
            self.get_logger().warn("Colour analysis unavailable; set UNKNOWN.")
        else:
            try:
                color = self._gradeCucumber(roiBgra)
                colorGrade = color["grade"]
                greenPct = float(color["green_pct"])
                yellowPct = float(color["yellow_pct"])
                glarePct = float(color["glare_pct"])
            except ValueError as error:
                self.get_logger().warn(f"Colour analysis rejected: {error}")

        # Request the defect render only when publishing inspection images.
        defectVis = None
        if self._defectModel is not None:
            defects = self._analyzeDefects(
                roiMaskedBgr, cropMask, self._defectModel,
                include_vis=self._publishImages,
            )
            defectCategory = defects["category"]
            rotPct = float(defects["rot_pct"])
            scarPct = float(defects["scar_pct"])
            defectVis = defects.get("vis")
        else:
            defectCategory = "UNKNOWN"
            rotPct = scarPct = math.nan

        grade, flags = self._assignGrade(curvatureCategory, colorGrade, defectCategory, confidence)

        images = self._encodeImages(roiBgra, roiMaskedBgr, cropMask,
                                     curvatureMetrics, defectVis)

        self._publishCurvature(header, message.instance_id, curvatureRatio, spineLength, curvatureCategory)
        self._publishColour(header, message.instance_id, yellowPct, greenPct, glarePct, colorGrade)
        defectResult = DefectResult(
            header=header, instance_id=message.instance_id, rot_present=rotPct > 0,
            rot_pct=rotPct, scar_pct=scarPct, category=defectCategory,
        )
        self._defectPub.publish(defectResult)
        self._publishGrade(header, message.instance_id, grade, confidence, flags, defectResult, images)

        self.get_logger().info(
            "Grade %s (conf %.2f) — curvature=%s colour=%s defects=%s flags=[%s]"
            % (grade, confidence, curvatureCategory, colorGrade, defectCategory, ", ".join(flags))
        )

    def _encodeImages(self, roiBgra, maskedBgr, mask, curvature, defectVis):
        if not self._publishImages:
            return {}

        images = {}
        alpha = mask.astype(np.uint8) * 255

        def encode(field, image):
            succeeded, data = cv2.imencode(".png", image)
            if succeeded:
                images[field] = data.tobytes()

        def encodeOverlay(field, image):
            overlay = cv2.cvtColor(image, cv2.COLOR_BGR2BGRA)
            overlay[:, :, 3] = alpha
            encode(field, overlay)

        try:
            encode("roi_png", roiBgra)
            if self._colorOverlay is not None:
                encodeOverlay("color_overlay_png", self._colorOverlay(roiBgra))
            if defectVis is not None:
                encodeOverlay("defects_png", np.asarray(defectVis))
        except Exception as error:
            self.get_logger().warn(f"Could not encode inspection image: {error}")

        if curvature is not None and self._plotCurvatureSummary is not None:
            try:
                import matplotlib.pyplot as plt

                figure = self._plotCurvatureSummary(curvature, original=maskedBgr)
                try:
                    buffer = BytesIO()
                    figure.savefig(buffer, format="png", dpi=150, bbox_inches="tight")
                    images["curvature_overlay_png"] = buffer.getvalue()
                finally:
                    plt.close(figure)
            except Exception as error:
                self.get_logger().warn(f"Could not encode curvature summary: {error}")

        return images

    # Publishing

    def _publishCurvature(self, header, instanceId, ratio, spineLength, category):
        self._curvaturePublisher.publish(CurvatureResult(
            header=header, instance_id=instanceId, ratio=float(ratio),
            spine_length_px=float(spineLength), category=category,
        ))

    def _publishColour(self, header, instanceId, yellow, green, glare, grade):
        self._colorPublisher.publish(ColourResult(
            header=header, instance_id=instanceId, yellow_pct=float(yellow),
            green_pct=float(green), glare_pct=float(glare), grade=grade,
        ))

    def _publishGrade(self, header, instanceId, grade, confidence, flags, defectResult, images):
        resultMessage = GradeResult(
            header=header, instance_id=instanceId, grade=grade,
            confidence=float(confidence), flags=list(flags), defects=defectResult, **images,
        )

        # Grasp target from the depth node's base-frame point.
        grasp = self._freshGrasp()
        if grasp is not None:
            resultMessage.pick_xyz.x = float(grasp["x"])
            resultMessage.pick_xyz.y = float(grasp["y"])
            resultMessage.pick_xyz.z = float(grasp["z"])
            resultMessage.pick_angle_rad = float(grasp["tilt"])
        else:
            # No fresh 3D point => no grasp target. sort_controller must not move.
            resultMessage.pick_xyz.x = resultMessage.pick_xyz.y = resultMessage.pick_xyz.z = 0.0
            resultMessage.pick_angle_rad = 0.0
            resultMessage.flags.append("no_grasp")
            depthResult = self._lastDepth
            self.get_logger().warn(
                "No usable grasp: "
                + (
                    "no depth_result received yet"
                    if depthResult is None
                    else f"depth stale/other frame (frame='{depthResult['frame']}', "
                    f"need '{self._graspFrame}')"
                )
                + " -> GradeResult.pick_xyz=0 (no_grasp)."
            )
        self._gradePublisher.publish(resultMessage)


def main(arguments=None) -> None:
    rclpy.init(args=arguments)
    node = None
    try:
        node = CucumberAnalysisNode()
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
