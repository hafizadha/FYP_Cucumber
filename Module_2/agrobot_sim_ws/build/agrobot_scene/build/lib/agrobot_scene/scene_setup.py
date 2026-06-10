#!/usr/bin/env python3
"""
Populates the MoveIt planning scene with:
  - A table (in front of the robot)
  - 3 bins on the table  (ripe / diseased / reject)

All coordinates are in the arm's 'base_link' frame.

Scene layout (top-down view, arm faces +X):

          +Y
           |
  [grade_a green] [grade_b yellow]   <-- A and B on +Y side
  ==================================
                                         --> +X
  ==================================
       [grade_c red]                  <-- C on opposite (-Y) side
           |
         ARM (base_link)

Run alongside the MoveIt demo:
  ros2 run agrobot_scene scene_setup
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from moveit_msgs.msg import CollisionObject, ObjectColor, PlanningScene
from shape_msgs.msg import SolidPrimitive
from std_msgs.msg import ColorRGBA
import time


# ── Scene dimensions (metres, relative to base_link) ──────────────────────────

TABLE_X       = 0.53  # distance in front of arm (pushed further away)
TABLE_Y       = 0.01
TABLE_Z       = 0.00 # table TOP surface level relative to base_link

TABLE_LENGTH  = 0.6
TABLE_WIDTH   = 1.0
TABLE_THICK   = 0.01

BIN_L, BIN_W, BIN_H = 0.23, 0.15, 0.1

# Bin positions: A and B on +Y side (arm's left), C on the opposite -Y side.
# Colors: A = green, B = yellow, C = red.
BINS = [
    {"name": "grade_a", "color": (0.20, 0.65, 0.20, 1.0),
     "x_offset": -0.10, "y_offset":  0.30},
    {"name": "grade_b", "color": (0.95, 0.85, 0.10, 1.0),
     "x_offset":  0.15, "y_offset":  0.30},
    {"name": "grade_c", "color": (0.85, 0.10, 0.10, 1.0),
     "x_offset":  -0.10, "y_offset": -0.30},
]

FRAME_ID = "base_link"


# ── Helper builders ───────────────────────────────────────────────────────────

def make_box_object(name, frame_id, x, y, z, lx, ly, lz):
    obj = CollisionObject()
    obj.id = name
    obj.header.frame_id = frame_id

    prim = SolidPrimitive()
    prim.type = SolidPrimitive.BOX
    prim.dimensions = [lx, ly, lz]

    pose = PoseStamped()
    pose.header.frame_id = frame_id
    pose.pose.position.x = x
    pose.pose.position.y = y
    pose.pose.position.z = z
    pose.pose.orientation.w = 1.0

    obj.primitives = [prim]
    obj.primitive_poses = [pose.pose]
    obj.operation = CollisionObject.ADD
    return obj


def make_color(name, r, g, b, a=1.0):
    c = ObjectColor()
    c.id = name
    c.color = ColorRGBA(r=float(r), g=float(g), b=float(b), a=float(a))
    return c


# ── Node ──────────────────────────────────────────────────────────────────────

class SceneSetup(Node):

    def __init__(self):
        super().__init__("scene_setup")

        self.scene_pub = self.create_publisher(
            PlanningScene, "/planning_scene", 10)

        self.get_logger().info("Waiting 3 s for MoveIt to start …")
        time.sleep(3.0)

        self.build_scene()

    def build_scene(self):
        objects = []
        colors = []

        # ── Table ─────────────────────────────────────────────────────────────
        table_centre_z = TABLE_Z - TABLE_THICK / 2.0
        objects.append(make_box_object(
            "table", FRAME_ID,
            TABLE_X, TABLE_Y, table_centre_z,
            TABLE_LENGTH, TABLE_WIDTH, TABLE_THICK
        ))
        colors.append(make_color("table", 0.60, 0.40, 0.20))   # brown

        # ── Bins (A + B on +Y side, C on -Y side) ─────────────────────────────
        bin_surface_z = TABLE_Z + BIN_H / 2.0

        for b in BINS:
            objects.append(make_box_object(
                b["name"], FRAME_ID,
                TABLE_X + b["x_offset"],
                TABLE_Y + b["y_offset"],
                bin_surface_z,
                BIN_L, BIN_W, BIN_H
            ))
            r, g, bl, a = b["color"]
            colors.append(make_color(b["name"], r, g, bl, a))

        # ── Publish ───────────────────────────────────────────────────────────
        scene_msg = PlanningScene()
        scene_msg.is_diff = True
        scene_msg.world.collision_objects = objects
        scene_msg.object_colors = colors

        self.scene_pub.publish(scene_msg)
        self.get_logger().info(
            f"Scene published: table + {len(BINS)} bins"
        )


def main(args=None):
    rclpy.init(args=args)
    node = SceneSetup()
    # Spin briefly so the message is processed, then exit
    rclpy.spin_once(node, timeout_sec=1.0)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()
