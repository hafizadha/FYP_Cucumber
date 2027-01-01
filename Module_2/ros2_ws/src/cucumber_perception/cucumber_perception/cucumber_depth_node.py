#!/usr/bin/env python3
"""Use registered depth and the cucumber mask to find a 3D pick point.

Transform the point from the camera frame to the arm frame using TF.
If TF is unavailable, the configured fallback keeps the camera frame."""
from __future__ import annotations

import math

import cv2
import numpy as np
import rclpy
import tf2_ros
from cv_bridge import CvBridge
from geometry_msgs.msg import PointStamped
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from rclpy.time import Time
from sensor_msgs.msg import CameraInfo, Image
from tf2_geometry_msgs import do_transform_point

from cucumber_msgs.msg import CucumberDetection, Depth3DResult


def _asUint8(sequence) -> np.ndarray:
    """Zero-copy view of a uint8[] message field (falls back to a copy)."""
    try:
        return np.frombuffer(sequence, dtype=np.uint8)
    except TypeError:
        return np.asarray(sequence, dtype=np.uint8)


class CucumberDepthNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_depth_node")

        declare = self.declare_parameter
        self._detectionsTopic = declare("detections_topic", "/cucumber/detections").value
        self._depthTopic = declare("depth_topic", "/camera/depth/image_raw").value
        self._cameraInfoTopic = declare("camera_info_topic", "/camera/color/camera_info").value
        self._cameraFrame = str(declare("camera_frame", "camera_color_optical_frame").value)
        # Empty target frame keeps the camera frame.
        self._targetFrame = str(declare("target_frame", "base_link").value).strip()
        self._tfTimeout = float(declare("tf_timeout_s", 0.1).value)
        self._fallbackCamera = bool(declare("fallback_to_camera_frame", True).value)
        self._depthScale = float(declare("depth_scale", 0.001).value)
        self._minDepth = float(declare("min_depth_m", 0.1).value)
        self._maxDepth = float(declare("max_depth_m", 3.0).value)

        self._bridge = CvBridge()
        self._focalLengthX = self._focalLengthY = self._principalPointX = self._principalPointY = None
        self._depth: np.ndarray | None = None
        self._depthEncoding = ""
        self._tfErrorLogged = False
        self._tfOkLogged = False

        self._tfBuffer = tf2_ros.Buffer()
        self._tfListener = tf2_ros.TransformListener(self._tfBuffer, self)

        self._depthPublisher = self.create_publisher(
            Depth3DResult, "/cucumber/depth_result", 10
        )

        self.create_subscription(
            CameraInfo, self._cameraInfoTopic, self._onCameraInfo,
            qos_profile_sensor_data,
        )
        self.create_subscription(
            Image, self._depthTopic, self._onDepth, qos_profile_sensor_data
        )
        self.create_subscription(
            CucumberDetection, self._detectionsTopic, self._onDetection, 10
        )

        self.get_logger().info(
            "Depth node ready: depth=%s info=%s frame=%s"
            % (self._depthTopic, self._cameraInfoTopic, self._cameraFrame)
        )

    # Inputs

    def _onCameraInfo(self, message: CameraInfo) -> None:
        if self._focalLengthX is not None:
            return
        self._focalLengthX = float(message.k[0])
        self._focalLengthY = float(message.k[4])
        self._principalPointX = float(message.k[2])
        self._principalPointY = float(message.k[5])
        self.get_logger().info(
            f"Intrinsics: fx={self._focalLengthX:.2f} fy={self._focalLengthY:.2f} "
            f"cx={self._principalPointX:.2f} cy={self._principalPointY:.2f}"
        )

    def _onDepth(self, message: Image) -> None:
        try:
            depthDataType = np.float32 if message.encoding == "32FC1" else np.uint16
            self._depth = np.asarray(
                self._bridge.imgmsg_to_cv2(message, desired_encoding="passthrough"),
                dtype=depthDataType,
            )
            self._depthEncoding = message.encoding
        except Exception as error:  # noqa: BLE001
            self.get_logger().warn(f"Depth conversion failed: {error}")

    # Back-projection

    def _onDetection(self, message: CucumberDetection) -> None:
        if self._focalLengthX is None:
            self.get_logger().warn("No camera_info yet; skipping depth.")
            return
        if self._depth is None:
            self.get_logger().warn("No depth frame yet; skipping depth.")
            return

        imageWidth, imageHeight = int(message.image_width), int(message.image_height)
        if imageWidth <= 0 or imageHeight <= 0:
            return

        roiWidth, roiHeight = int(message.roi_width), int(message.roi_height)
        if roiWidth <= 0 or roiHeight <= 0:
            return
        roiBytes = _asUint8(message.roi_bgra)
        if roiBytes.size != roiWidth * roiHeight * 4:
            return
        cropMask = roiBytes.reshape(roiHeight, roiWidth, 4)[:, :, 3] > 0
        if not cropMask.any():
            return

        # Mask pixels in full-image coordinates (crop is at the bbox offset).
        cropLeft, cropTop = int(message.bbox_x), int(message.bbox_y)
        pixelRows, pixelColumns = np.nonzero(cropMask)
        imageColumns, imageRows = pixelColumns + cropLeft, pixelRows + cropTop

        depth = self._depth
        if depth.shape[:2] != (imageHeight, imageWidth):
            # Registered depth should match colour; resize as a safety net.
            depth = cv2.resize(
                depth, (imageWidth, imageHeight), interpolation=cv2.INTER_NEAREST
            )

        scale = 1.0 if self._depthEncoding == "32FC1" else self._depthScale
        depthSamples = depth[imageRows, imageColumns].astype(np.float32) * scale
        valid = (depthSamples > self._minDepth) & (depthSamples < self._maxDepth)
        if not np.any(valid):
            self.get_logger().warn(
                "No valid depth over the cucumber mask; skipping."
            )
            return

        positionZ = float(np.median(depthSamples[valid]))
        centroidColumn, centroidRow = float(message.centroid_x), float(message.centroid_y)
        positionX = (centroidColumn - self._principalPointX) * positionZ / self._focalLengthX
        positionY = (centroidRow - self._principalPointY) * positionZ / self._focalLengthY
        distance = math.sqrt(positionX * positionX + positionY * positionY + positionZ * positionZ)
        tilt = self._tiltAngle(imageColumns, imageRows)

        targetX, targetY, targetZ, frameId = self._resolvePoint(message.header, positionX, positionY, positionZ)
        self._publishDepthResult(message, targetX, targetY, targetZ, tilt, frameId)

        self.get_logger().info(
            "Depth %s [%s]: (X %.3f, Y %.3f, Z %.3f) m  dist %.3f m  tilt %.1f deg"
            % (message.instance_id, frameId, targetX, targetY, targetZ, distance, math.degrees(tilt))
        )

    def _resolvePoint(
        self, header, positionX: float, positionY: float, positionZ: float
    ) -> tuple[float, float, float, str]:
        """Transform a camera-optical point into ``target_frame`` via TF.

        Falls back to the untransformed camera-frame point when TF is
        unavailable (and ``fallback_to_camera_frame``), or when no target frame
        is configured. Returns ``(x, y, z, frame_id)``.
        """
        if not self._targetFrame or self._targetFrame == self._cameraFrame:
            return positionX, positionY, positionZ, self._cameraFrame

        cameraPoint = PointStamped()
        cameraPoint.header = header
        cameraPoint.header.frame_id = self._cameraFrame
        cameraPoint.point.x, cameraPoint.point.y, cameraPoint.point.z = float(positionX), float(positionY), float(positionZ)

        transform = None
        try:
            transform = self._tfBuffer.lookup_transform(
                self._targetFrame, self._cameraFrame, header.stamp,
                timeout=Duration(seconds=self._tfTimeout),
            )
        except (tf2_ros.LookupException, tf2_ros.ConnectivityException,
                tf2_ros.ExtrapolationException):
            # Stamp may be slightly behind the TF buffer; retry at latest.
            try:
                transform = self._tfBuffer.lookup_transform(
                    self._targetFrame, self._cameraFrame, Time(),
                    timeout=Duration(seconds=self._tfTimeout),
                )
            except Exception as error:  # noqa: BLE001
                if not self._tfErrorLogged:
                    self.get_logger().warn(
                        f"No TF {self._cameraFrame} -> {self._targetFrame} "
                        f"({error}); publishing camera-frame point."
                    )
                    self._tfErrorLogged = True
                if self._fallbackCamera:
                    return positionX, positionY, positionZ, self._cameraFrame
                return 0.0, 0.0, 0.0, self._cameraFrame

        if not self._tfOkLogged:
            self.get_logger().info(
                f"TF {self._cameraFrame} -> {self._targetFrame} OK; "
                "publishing base-frame pick point."
            )
            self._tfOkLogged = True

        transformedPoint = do_transform_point(cameraPoint, transform)
        return transformedPoint.point.x, transformedPoint.point.y, transformedPoint.point.z, self._targetFrame

    def _tiltAngle(self, pixelColumns: np.ndarray, pixelRows: np.ndarray) -> float:
        """Major-axis orientation of the mask, wrapped to [-pi/2, pi/2]."""
        pixelCoordinates = np.column_stack([pixelColumns, pixelRows]).astype(np.float32)
        pixelCoordinates -= pixelCoordinates.mean(axis=0, keepdims=True)
        covariance = np.cov(pixelCoordinates.T)
        eigenvalues, eigenvectors = np.linalg.eigh(covariance)
        axisX, axisY = eigenvectors[:, int(np.argmax(eigenvalues))]
        angle = math.atan2(axisY, axisX)
        if angle > math.pi / 2:
            angle -= math.pi
        elif angle < -math.pi / 2:
            angle += math.pi
        return angle

    # Outputs

    def _publishDepthResult(
        self, message: CucumberDetection, positionX: float, positionY: float, positionZ: float, tilt: float,
        frameId: str,
    ) -> None:
        resultMessage = Depth3DResult()
        resultMessage.header = message.header
        resultMessage.header.frame_id = frameId
        resultMessage.instance_id = message.instance_id
        resultMessage.centroid_xyz.x, resultMessage.centroid_xyz.y, resultMessage.centroid_xyz.z = float(positionX), float(positionY), float(positionZ)
        resultMessage.tilt_angle_rad = float(tilt)
        resultMessage.depth_m = float(positionZ)
        self._depthPublisher.publish(resultMessage)


def main(arguments=None) -> None:
    rclpy.init(args=arguments)
    node = None
    try:
        node = CucumberDepthNode()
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
