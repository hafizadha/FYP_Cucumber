#!/usr/bin/env python3
"""Find cucumber masks in camera frames and publish the best detection.

Use the latest frame only. The ROI alpha channel carries the cucumber mask.
Scanning pauses while the arm sorts; preview rendering has its own rate limit."""
from __future__ import annotations

import time

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import HistoryPolicy, QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import Image
from std_msgs.msg import Bool

from cucumber_msgs.msg import CucumberDetection, GradeResult

from cucumber_perception.module1 import ensureModule1OnPath


def resolveDefaultWeights() -> str:
    """Resolve the cucumber segmentation weights from Module_1/config.yaml."""
    ensureModule1OnPath()
    try:
        from config import load_config  # Module 1 config loader

        return str(load_config().paths.cucumber_seg)
    except Exception:
        return ""


class CucumberSegNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_seg_node")

        self.declare_parameter("color_topic", "/camera/color/image_raw")
        self.declare_parameter("weights", resolveDefaultWeights())
        self.declare_parameter("imgsz", 1024)
        self.declare_parameter("conf", 0.8)
        self.declare_parameter("iou", 0.7)
        self.declare_parameter("retina_masks", True)
        self.declare_parameter("process_rate_hz", 10.0)
        self.declare_parameter("device", "")
        self.declare_parameter("publish_roi", True)
        self.declare_parameter("roi_pad", 2)
        self.declare_parameter("publish_vis", False)
        self.declare_parameter("vis_rate_hz", 5.0)
        # Optional GPU saving: pause inference for this long after a grade is
        # published (arm is sorting). 0.0 = never pause (default, no timing change).
        self.declare_parameter("pause_after_grade_s", 0.0)
        # Scan latch: sort_controller publishes false on this topic while
        # SORTING so YOLO idles (no detections while the arm moves).
        self.declare_parameter("scan_enable_topic", "/cucumber/scan_enable")
        self.declare_parameter("scan_enabled", True)

        self._colorTopic = self.get_parameter("color_topic").value
        self._weights = self.get_parameter("weights").value
        self._imgsz = int(self.get_parameter("imgsz").value)
        self._conf = float(self.get_parameter("conf").value)
        self._iou = float(self.get_parameter("iou").value)
        self._retinaMasks = bool(self.get_parameter("retina_masks").value)
        self._processingRateHz = float(self.get_parameter("process_rate_hz").value)
        self._device = self.get_parameter("device").value
        self._publishRoi = bool(self.get_parameter("publish_roi").value)
        self._roiPadding = int(self.get_parameter("roi_pad").value)
        self._publishVis = bool(self.get_parameter("publish_vis").value)
        self._previewRateHz = float(self.get_parameter("vis_rate_hz").value)
        self._lastVis = 0.0
        self._latestImage: Image | None = None
        self._pauseAfterGradeS = float(
            self.get_parameter("pause_after_grade_s").value
        )
        self._pausedUntil = 0.0
        self._scanEnableTopic = self.get_parameter("scan_enable_topic").value
        self._scanEnabled = bool(self.get_parameter("scan_enabled").value)

        # Module 1 mask cleaning (largest connected component + hole fill),
        # reused not copied. Falls back to the raw mask if unavailable.
        self._cleanMask = None
        try:
            ensureModule1OnPath()
            from mask_utils import clean_mask

            self._cleanMask = clean_mask
        except Exception as error:  # noqa: BLE001
            self.get_logger().warn(
                f"mask_utils.clean_mask unavailable ({error}); ROI alpha uses raw mask."
            )

        # Empty weights (e.g. the YAML default) => resolve from Module_1/config.yaml.
        if not self._weights:
            self._weights = resolveDefaultWeights()

        if not self._weights:
            raise RuntimeError(
                "No YOLO weights resolved. Set the 'weights' parameter explicitly."
            )

        from ultralytics import YOLO  # lazy: keep non-inference runs light


        self._bridge = CvBridge()
        self.get_logger().info(f"Loading YOLOv11-seg weights: {self._weights}")
        self._model = YOLO(self._weights)
        self.get_logger().info(
            f"Model ready. device='{self._device or 'auto'}' imgsz={self._imgsz} "
            f"conf={self._conf} iou={self._iou} rate={self._processingRateHz} Hz"
        )

        self._detectionPublisher = self.create_publisher(
            CucumberDetection, "/cucumber/detections", 10
        )
        self._previewPublisher = self.create_publisher(Image, "/cucumber/vis_frame", 1)
        self._subscription = self.create_subscription(
            Image, self._colorTopic, self._onImage,
            QoSProfile(history=HistoryPolicy.KEEP_LAST, depth=1,
                       reliability=ReliabilityPolicy.BEST_EFFORT),
        )

        # Optional inference pause while the arm sorts (accuracy-neutral).
        if self._pauseAfterGradeS > 0.0:
            self.create_subscription(
                GradeResult, "/cucumber/grade_result", self._onGrade, 10
            )

        # Scan latch: sort_controller publishes false during SORTING.
        self.create_subscription(
            Bool, self._scanEnableTopic, self._onScanEnable, 10
        )

        if self._processingRateHz > 0.0:
            self.create_timer(1.0 / self._processingRateHz, self._processLatest)
        self.get_logger().info(f"Subscribed to colour topic: {self._colorTopic}")

    # Inference

    def _onGrade(self, message: GradeResult) -> None:
        self._pausedUntil = time.monotonic() + self._pauseAfterGradeS

    def _onScanEnable(self, message: Bool) -> None:
        enabled = bool(message.data)
        if enabled != self._scanEnabled:
            self.get_logger().info(
                f"Scan {'enabled' if enabled else 'disabled'} (sort latch)."
            )
        self._scanEnabled = enabled
        # A queued pre-sort image must not be reused after scanning resumes.
        self._latestImage = None

    def _onImage(self, message: Image) -> None:
        if self._processingRateHz <= 0.0:
            self._processImage(message)
        elif self._scanEnabled:
            self._latestImage = message

    def _processLatest(self) -> None:
        message, self._latestImage = self._latestImage, None
        if message is not None:
            self._processImage(message)

    def _processImage(self, message: Image) -> None:
        if not self._scanEnabled:
            return
        now = time.monotonic()
        if now < self._pausedUntil:
            return

        try:
            frame = self._bridge.imgmsg_to_cv2(message, desired_encoding="bgr8")
        except Exception as error:  # noqa: BLE001
            self.get_logger().warn(f"cv_bridge conversion failed: {error}")
            return

        try:
            results = self._model.predict(
                source=frame,
                imgsz=self._imgsz,
                conf=self._conf,
                iou=self._iou,
                retina_masks=self._retinaMasks,
                device=self._device or None,
                verbose=False,
            )
        except Exception as error:
            self.get_logger().error(f"YOLO inference failed: {error}")
            return

        result = results[0]
        visPeriod = 1.0 / self._previewRateHz if self._previewRateHz > 0 else 0.0
        if (self._publishVis and self._previewPublisher.get_subscription_count() > 0
                and time.monotonic() - self._lastVis >= visPeriod):
            # Preview cadence is independent of inference; drawing every mask
            # at 15 Hz wastes work when the dashboard displays only 5 Hz.
            self._publishVisFrame(result.plot(), message.header)
            self._lastVis = time.monotonic()

        masks = getattr(result, "masks", None)
        boxes = getattr(result, "boxes", None)
        if masks is None or boxes is None or len(boxes) == 0:
            return

        confidence = boxes.conf.detach().cpu().numpy().astype(np.float32)
        bestDetectionIndex = int(np.argmax(confidence))
        inferenceMask = masks.data[bestDetectionIndex].detach().cpu().numpy()
        detection = self._buildDetection(inferenceMask, float(confidence[bestDetectionIndex]), frame, message.header)
        if detection is not None:
            self._detectionPublisher.publish(detection)

    def _buildDetection(self, inferenceMask: np.ndarray, confidence: float, frame: np.ndarray, header):
        frameHeight, frameWidth = frame.shape[:2]

        # Full-resolution binary mask for the chosen instance.
        if inferenceMask.shape != (frameHeight, frameWidth):
            inferenceMask = cv2.resize(
                inferenceMask, (frameWidth, frameHeight), interpolation=cv2.INTER_NEAREST
            )
        binaryMask = inferenceMask > 0.5

        if self._cleanMask is not None:
            binaryMask = self._cleanMask(binaryMask)

        # ROI = the cucumber mask itself, not the detection box: crop to the
        # tight extent of the cleaned mask (plus a small margin).
        pixelRows, pixelColumns = np.nonzero(binaryMask)
        if pixelColumns.size == 0:
            self.get_logger().warn("Mask empty after cleaning; no detection published.")
            return None

        roiPadding = int(self._roiPadding)
        roiLeft = max(0, int(pixelColumns.min()) - roiPadding)
        roiRight = min(frameWidth, int(pixelColumns.max()) + 1 + roiPadding)
        roiTop = max(0, int(pixelRows.min()) - roiPadding)
        roiBottom = min(frameHeight, int(pixelRows.max()) + 1 + roiPadding)
        roiWidth = roiRight - roiLeft
        roiHeight = roiBottom - roiTop

        stamp = header.stamp
        instanceId = (
            f"{stamp.sec}_{stamp.nanosec}"
            if (stamp.sec or stamp.nanosec)
            else f"{self.get_clock().now().nanoseconds}"
        )

        # Build the CucumberDetection message
        resultMessage = CucumberDetection()
        resultMessage.header = header
        resultMessage.instance_id = instanceId
        resultMessage.confidence = confidence
        resultMessage.image_width = int(frameWidth)
        resultMessage.image_height = int(frameHeight)
        resultMessage.bbox_x = roiLeft
        resultMessage.bbox_y = roiTop
        resultMessage.bbox_width = roiWidth
        resultMessage.bbox_height = roiHeight
        resultMessage.centroid_x = float(pixelColumns.mean())
        resultMessage.centroid_y = float(pixelRows.mean())
        resultMessage.mask_area = int(pixelColumns.size)

        if self._publishRoi and roiWidth > 0 and roiHeight > 0:
            cropBgr = frame[roiTop:roiBottom, roiLeft:roiRight]
            cropMask = binaryMask[roiTop:roiBottom, roiLeft:roiRight].astype(np.uint8) * 255
            roiBgra = cv2.cvtColor(cropBgr, cv2.COLOR_BGR2BGRA)
            roiBgra[:, :, 3] = cropMask
            resultMessage.roi_width = int(roiWidth)
            resultMessage.roi_height = int(roiHeight)
            resultMessage.roi_bgra = roiBgra.reshape(-1).tobytes()

        return resultMessage

    # Publishing helpers

    def _publishVisFrame(self, annotated: np.ndarray, header) -> None:
        previewMessage = self._bridge.cv2_to_imgmsg(annotated, encoding="bgr8")
        previewMessage.header = header
        self._previewPublisher.publish(previewMessage)


def main(arguments=None) -> None:
    rclpy.init(args=arguments)
    node = None
    try:
        node = CucumberSegNode()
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
