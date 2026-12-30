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


def _as_uint8(seq) -> np.ndarray:
    """Zero-copy view of a uint8[] message field (falls back to a copy)."""
    try:
        return np.frombuffer(seq, dtype=np.uint8)
    except TypeError:
        return np.asarray(seq, dtype=np.uint8)


class CucumberDepthNode(Node):
    def __init__(self) -> None:
        super().__init__("cucumber_depth_node")

        declare = self.declare_parameter
        self._detections_topic = declare("detections_topic", "/cucumber/detections").value
        self._depth_topic = declare("depth_topic", "/camera/depth/image_raw").value
        self._camera_info_topic = declare("camera_info_topic", "/camera/color/camera_info").value
        self._camera_frame = str(declare("camera_frame", "camera_color_optical_frame").value)
        # Empty target frame keeps the camera frame.
        self._target_frame = str(declare("target_frame", "base_link").value).strip()
        self._tf_timeout = float(declare("tf_timeout_s", 0.1).value)
        self._fallback_camera = bool(declare("fallback_to_camera_frame", True).value)
        self._depth_scale = float(declare("depth_scale", 0.001).value)
        self._min_depth = float(declare("min_depth_m", 0.1).value)
        self._max_depth = float(declare("max_depth_m", 3.0).value)

        self._bridge = CvBridge()
        self._fx = self._fy = self._cx = self._cy = None
        self._depth: np.ndarray | None = None
        self._depth_encoding = ""
        self._tf_error_logged = False
        self._tf_ok_logged = False

        self._tf_buffer = tf2_ros.Buffer()
        self._tf_listener = tf2_ros.TransformListener(self._tf_buffer, self)

        self._depth_pub = self.create_publisher(
            Depth3DResult, "/cucumber/depth_result", 10
        )

        self.create_subscription(
            CameraInfo, self._camera_info_topic, self._on_camera_info,
            qos_profile_sensor_data,
        )
        reliable_depth = declare("reliable_depth", False).value
        self.create_subscription(
            Image, self._depth_topic, self._on_depth, 1 if reliable_depth else qos_profile_sensor_data
        )
        self.create_subscription(
            CucumberDetection, self._detections_topic, self._on_detection, 10
        )

        self.get_logger().info(
            "Depth node ready: depth=%s info=%s frame=%s"
            % (self._depth_topic, self._camera_info_topic, self._camera_frame)
        )

    # Inputs

    def _on_camera_info(self, msg: CameraInfo) -> None:
        if self._fx is not None:
            return
        self._fx = float(msg.k[0])
        self._fy = float(msg.k[4])
        self._cx = float(msg.k[2])
        self._cy = float(msg.k[5])
        self.get_logger().info(
            f"Intrinsics: fx={self._fx:.2f} fy={self._fy:.2f} "
            f"cx={self._cx:.2f} cy={self._cy:.2f}"
        )

    def _on_depth(self, msg: Image) -> None:
        try:
            dtype = np.float32 if msg.encoding == "32FC1" else np.uint16
            self._depth = np.asarray(
                self._bridge.imgmsg_to_cv2(msg, desired_encoding="passthrough"),
                dtype=dtype,
            )
            self._depth_encoding = msg.encoding
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"Depth conversion failed: {exc}")

    # Back-projection

    def _on_detection(self, msg: CucumberDetection) -> None:
        if self._fx is None:
            self.get_logger().warn("No camera_info yet; skipping depth.")
            return
        if self._depth is None:
            self.get_logger().warn("No depth frame yet; skipping depth.")
            return

        w, h = int(msg.image_width), int(msg.image_height)
        if w <= 0 or h <= 0:
            return

        roi_width, roi_height = int(msg.roi_width), int(msg.roi_height)
        if roi_width <= 0 or roi_height <= 0:
            return
        raw = _as_uint8(msg.roi_bgra)
        if raw.size != roi_width * roi_height * 4:
            return
        crop_mask = raw.reshape(roi_height, roi_width, 4)[:, :, 3] > 0
        if not crop_mask.any():
            return

        # Mask pixels in full-image coordinates (crop is at the bbox offset).
        bx, by = int(msg.bbox_x), int(msg.bbox_y)
        ys, xs = np.nonzero(crop_mask)
        gx, gy = xs + bx, ys + by

        depth = self._depth
        if depth.shape[:2] != (h, w):
            # Registered depth should match colour; resize as a safety net.
            depth = cv2.resize(
                depth, (w, h), interpolation=cv2.INTER_NEAREST
            )

        scale = 1.0 if self._depth_encoding == "32FC1" else self._depth_scale
        d = depth[gy, gx].astype(np.float32) * scale
        valid = (d > self._min_depth) & (d < self._max_depth)
        if not np.any(valid):
            self.get_logger().warn(
                "No valid depth over the cucumber mask; skipping."
            )
            return

        z = float(np.median(d[valid]))
        u, v = float(msg.centroid_x), float(msg.centroid_y)
        x = (u - self._cx) * z / self._fx
        y = (v - self._cy) * z / self._fy
        distance = math.sqrt(x * x + y * y + z * z)
        tilt = self._tilt_angle(gx, gy)

        bx, by, bz, frame_id = self._resolve_point(msg.header, x, y, z)
        self._publish_depth_result(msg, bx, by, bz, tilt, frame_id)

        self.get_logger().info(
            "Depth %s [%s]: (X %.3f, Y %.3f, Z %.3f) m  dist %.3f m  tilt %.1f deg"
            % (msg.instance_id, frame_id, bx, by, bz, distance, math.degrees(tilt))
        )

    def _resolve_point(
        self, header, x: float, y: float, z: float
    ) -> tuple[float, float, float, str]:
        """Transform a camera-optical point into ``target_frame`` via TF.

        Falls back to the untransformed camera-frame point when TF is
        unavailable (and ``fallback_to_camera_frame``), or when no target frame
        is configured. Returns ``(x, y, z, frame_id)``.
        """
        if not self._target_frame or self._target_frame == self._camera_frame:
            return x, y, z, self._camera_frame

        camera_point = PointStamped()
        camera_point.header = header
        camera_point.header.frame_id = self._camera_frame
        camera_point.point.x, camera_point.point.y, camera_point.point.z = float(x), float(y), float(z)

        transform = None
        try:
            transform = self._tf_buffer.lookup_transform(
                self._target_frame, self._camera_frame, header.stamp,
                timeout=Duration(seconds=self._tf_timeout),
            )
        except (tf2_ros.LookupException, tf2_ros.ConnectivityException,
                tf2_ros.ExtrapolationException):
            # Stamp may be slightly behind the TF buffer; retry at latest.
            try:
                transform = self._tf_buffer.lookup_transform(
                    self._target_frame, self._camera_frame, Time(),
                    timeout=Duration(seconds=self._tf_timeout),
                )
            except Exception as exc:  # noqa: BLE001
                if not self._tf_error_logged:
                    self.get_logger().warn(
                        f"No TF {self._camera_frame} -> {self._target_frame} "
                        f"({exc}); publishing camera-frame point."
                    )
                    self._tf_error_logged = True
                if self._fallback_camera:
                    return x, y, z, self._camera_frame
                return 0.0, 0.0, 0.0, self._camera_frame

        if not self._tf_ok_logged:
            self.get_logger().info(
                f"TF {self._camera_frame} -> {self._target_frame} OK; "
                "publishing base-frame pick point."
            )
            self._tf_ok_logged = True

        out = do_transform_point(camera_point, transform)
        return out.point.x, out.point.y, out.point.z, self._target_frame

    def _tilt_angle(self, xs: np.ndarray, ys: np.ndarray) -> float:
        """Major-axis orientation of the mask, wrapped to [-pi/2, pi/2]."""
        pts = np.column_stack([xs, ys]).astype(np.float32)
        pts -= pts.mean(axis=0, keepdims=True)
        cov = np.cov(pts.T)
        eigvals, eigvecs = np.linalg.eigh(cov)
        vx, vy = eigvecs[:, int(np.argmax(eigvals))]
        angle = math.atan2(vy, vx)
        if angle > math.pi / 2:
            angle -= math.pi
        elif angle < -math.pi / 2:
            angle += math.pi
        return angle

    # Outputs

    def _publish_depth_result(
        self, msg: CucumberDetection, x: float, y: float, z: float, tilt: float,
        frame_id: str,
    ) -> None:
        out = Depth3DResult()
        out.header = msg.header
        out.header.frame_id = frame_id
        out.instance_id = msg.instance_id
        out.centroid_xyz.x, out.centroid_xyz.y, out.centroid_xyz.z = float(x), float(y), float(z)
        out.tilt_angle_rad = float(tilt)
        out.depth_m = float(z)
        self._depth_pub.publish(out)


def main(args=None) -> None:
    rclpy.init(args=args)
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
