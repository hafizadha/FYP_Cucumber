#!/usr/bin/env python3
"""
cucumber_depth_node — Week 3 depth back-projection (PLAN.md).

Subscribes to the single-instance ``/cucumber/detections`` stream, the camera
depth stream and the colour ``camera_info``, and back-projects the detection's
mask centroid to a 3D point:

    u, v = mask centroid (px)
    Z    = median-pooled depth over the mask (m)
    X    = (u - cx) * Z / fx
    Y    = (v - cy) * Z / fy

The point is then transformed from the **camera optical frame**
(``camera_frame``) into the arm's ``target_frame`` (default ``base_link``) via TF
so the published XYZ is directly usable as the arm's ``pick_xyz``. The camera is
mounted on the arm (``camera_link`` is a fixed child of ``link_5``), so the full
``camera_color_optical_frame -> base_link`` chain resolves at runtime — no extra
static transform is needed in simulation.

Publishes:

  * ``/cucumber/depth_result``  (``cucumber_msgs/Depth3DResult``)
  * ``/cucumber/depth/vis_frame`` (``sensor_msgs/Image``) — mask + box + XYZ/distance

An optional live ``cv2.imshow`` window (``show_window``) mirrors the cocoa-pod
bringup so the feed, bounding box and ``X/Y/Z`` + distance can be eyeballed.

Requires ``depth_registration:=true`` on the camera so depth is pixel-aligned to
colour (see ``cucumber_bringup/launch/camera.launch.py``).
"""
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

        self.declare_parameter("detections_topic", "/cucumber/detections")
        self.declare_parameter("depth_topic", "/camera/depth/image_raw")
        self.declare_parameter("color_topic", "/camera/color/image_raw")
        self.declare_parameter("camera_info_topic", "/camera/color/camera_info")
        self.declare_parameter("camera_frame", "camera_color_optical_frame")
        # Arm frame the XYZ is transformed into (via TF) for direct use as
        # pick_xyz. Empty => keep the camera frame (no TF lookup).
        self.declare_parameter("target_frame", "base_link")
        self.declare_parameter("tf_timeout_s", 0.1)
        # If the TF lookup fails, publish the un-transformed camera-frame point
        # (with header.frame_id = camera_frame) instead of dropping the result.
        self.declare_parameter("fallback_to_camera_frame", True)
        self.declare_parameter("depth_scale", 0.001)
        self.declare_parameter("min_depth_m", 0.1)
        self.declare_parameter("max_depth_m", 3.0)
        self.declare_parameter("show_window", True)
        self.declare_parameter("publish_vis", True)

        self._detections_topic = self.get_parameter("detections_topic").value
        self._depth_topic = self.get_parameter("depth_topic").value
        self._color_topic = self.get_parameter("color_topic").value
        self._camera_info_topic = self.get_parameter("camera_info_topic").value
        self._camera_frame = str(self.get_parameter("camera_frame").value)
        self._target_frame = str(self.get_parameter("target_frame").value).strip()
        self._tf_timeout = float(self.get_parameter("tf_timeout_s").value)
        self._fallback_camera = bool(
            self.get_parameter("fallback_to_camera_frame").value
        )
        self._depth_scale = float(self.get_parameter("depth_scale").value)
        self._min_depth = float(self.get_parameter("min_depth_m").value)
        self._max_depth = float(self.get_parameter("max_depth_m").value)
        self._show_window = bool(self.get_parameter("show_window").value)
        self._publish_vis = bool(self.get_parameter("publish_vis").value)

        self._bridge = CvBridge()
        self._fx = self._fy = self._cx = self._cy = None
        self._depth: np.ndarray | None = None
        self._depth_encoding = ""
        self._color: np.ndarray | None = None
        self._window_error_logged = False
        self._tf_error_logged = False
        self._tf_ok_logged = False

        # Initiatiliase TF2 listeners and buffer using tf2_ros
        self._tf_buffer = tf2_ros.Buffer()
        self._tf_listener = tf2_ros.TransformListener(self._tf_buffer, self)

        self._depth_pub = self.create_publisher(
            Depth3DResult, "/cucumber/depth_result", 10
        )
        self._vis_pub = self.create_publisher(Image, "/cucumber/depth/vis_frame", 10)

        self.create_subscription(
            CameraInfo, self._camera_info_topic, self._on_camera_info,
            qos_profile_sensor_data,
        )
        self.create_subscription(
            Image, self._depth_topic, self._on_depth, qos_profile_sensor_data
        )
        # Colour is only needed to render the optional depth overlay. Skipping
        # the subscription avoids a 30 Hz BGR conversion on the robot when the
        # dashboard consumes /cucumber/vis_frame from the seg node instead.
        if self._publish_vis or self._show_window:
            self.create_subscription(
                Image, self._color_topic, self._on_color, qos_profile_sensor_data
            )
        self.create_subscription(
            CucumberDetection, self._detections_topic, self._on_detection, 10
        )

        self.get_logger().info(
            "Depth node ready: depth=%s info=%s frame=%s"
            % (self._depth_topic, self._camera_info_topic, self._camera_frame)
        )

    # ── inputs ────────────────────────────────────────────────────────────────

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
            if msg.encoding == "32FC1":
                self._depth = np.asarray(
                    self._bridge.imgmsg_to_cv2(msg, desired_encoding="passthrough"),
                    dtype=np.float32,
                )
            else:  # 16UC1 millimetres (Gemini default)
                self._depth = np.asarray(
                    self._bridge.imgmsg_to_cv2(msg, desired_encoding="passthrough"),
                    dtype=np.uint16,
                )
            self._depth_encoding = msg.encoding
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"Depth conversion failed: {exc}")

    def _on_color(self, msg: Image) -> None:
        try:
            self._color = self._bridge.imgmsg_to_cv2(msg, desired_encoding="bgr8")
        except Exception as exc:  # noqa: BLE001
            self.get_logger().warn(f"Colour conversion failed: {exc}")

    # ── back-projection ───────────────────────────────────────────────────────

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

        rw, rh = int(msg.roi_width), int(msg.roi_height)
        if rw <= 0 or rh <= 0:
            return
        raw = _as_uint8(msg.roi_bgra)
        if raw.size != rw * rh * 4:
            return
        roi = raw.reshape(rh, rw, 4)
        crop_mask = roi[:, :, 3] > 0
        if not crop_mask.any():
            return

        # Mask pixels in full-image coordinates (crop is at the bbox offset).
        bx, by = int(msg.bbox_x), int(msg.bbox_y)
        ys, xs = np.nonzero(crop_mask)
        gx = xs + bx
        gy = ys + by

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
        
        u = float(msg.centroid_x)
        v = float(msg.centroid_y)
        x = (u - self._cx) * z / self._fx
        y = (v - self._cy) * z / self._fy
        distance = math.sqrt(x * x + y * y + z * z)
        tilt = self._tilt_angle(gx, gy)

        bx, by, bz, frame_id = self._resolve_point(msg.header, x, y, z)



        self._publish_depth_result(msg, bx, by, bz, tilt, frame_id)
        if self._publish_vis or self._show_window:
            self._annotate(
                msg, roi, crop_mask, (u, v), bx, by, bz, distance, frame_id, True
            )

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

        pt = PointStamped()
        pt.header = header
        pt.header.frame_id = self._camera_frame
        pt.point.x, pt.point.y, pt.point.z = float(x), float(y), float(z)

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

        out = do_transform_point(pt, transform)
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

    # ── outputs ───────────────────────────────────────────────────────────────

    def _publish_depth_result(
        self, msg: CucumberDetection, x: float, y: float, z: float, tilt: float,
        frame_id: str,
    ) -> None:
        out = Depth3DResult()
        out.header = msg.header
        out.header.frame_id = frame_id
        out.instance_id = msg.instance_id
        out.centroid_xyz.x = float(x)
        out.centroid_xyz.y = float(y)
        out.centroid_xyz.z = float(z)
        out.tilt_angle_rad = float(tilt)
        out.depth_m = float(z)
        self._depth_pub.publish(out)

    def _annotate(
        self,
        msg: CucumberDetection,
        roi: np.ndarray,
        crop_mask: np.ndarray,
        centroid: tuple[float, float],
        x: float,
        y: float,
        z: float,
        distance: float,
        frame_id: str,
        have_depth: bool,
    ) -> None:
        w, h = int(msg.image_width), int(msg.image_height)
        if self._color is not None and self._color.shape[:2] == (h, w):
            vis = self._color.copy()
        else:
            vis = np.zeros((h, w, 3), np.uint8)

        # Mask overlay + outline drawn in place on the ROI sub-region only.
        x1 = int(msg.bbox_x)
        y1 = int(msg.bbox_y)
        rh, rw = crop_mask.shape
        region = vis[y1:y1 + rh, x1:x1 + rw]
        if region.shape[:2] == crop_mask.shape:
            colored = region.copy()
            colored[crop_mask] = (0, 255, 0)
            region[:] = cv2.addWeighted(region, 0.6, colored, 0.4, 0)
            contours, _ = cv2.findContours(
                crop_mask.astype(np.uint8), cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE,
            )
            cv2.drawContours(region, contours, -1, (0, 255, 0), 2)

        x2 = x1 + int(msg.bbox_width)
        y2 = y1 + int(msg.bbox_height)
        cv2.rectangle(vis, (x1, y1), (x2, y2), (0, 255, 255), 2)

        cu, cv_ = int(centroid[0]), int(centroid[1])
        cv2.drawMarker(vis, (cu, cv_), (0, 0, 255), cv2.MARKER_CROSS, 16, 2)

        if have_depth:
            label = f"cucumber {msg.confidence:.2f} | {z:.2f}m (dist {distance:.2f}m)"
            xyz_text = f"[{frame_id}] X:{x:.3f} Y:{y:.3f} Z:{z:.3f} m"
        else:
            label = f"cucumber {msg.confidence:.2f} | no depth"
            xyz_text = ""
        cv2.putText(
            vis, label, (x1, max(15, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2,
        )
        if xyz_text:
            cv2.putText(
                vis, xyz_text, (x1, y2 + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1,
            )

        if self._publish_vis:
            out = self._bridge.cv2_to_imgmsg(vis, encoding="bgr8")
            out.header = msg.header
            self._vis_pub.publish(out)

        if self._show_window:
            try:
                cv2.imshow("Cucumber 3D Detection", vis)
                cv2.waitKey(1)
            except Exception as exc:  # noqa: BLE001
                if not self._window_error_logged:
                    self.get_logger().warn(
                        f"cv2.imshow unavailable ({exc}); set show_window:=false."
                    )
                    self._window_error_logged = True

    def destroy_node(self) -> bool:
        if self._show_window:
            try:
                cv2.destroyAllWindows()
            except Exception:  # noqa: BLE001
                pass
        return super().destroy_node()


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
