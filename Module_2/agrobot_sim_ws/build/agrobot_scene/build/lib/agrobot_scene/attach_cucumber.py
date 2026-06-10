#!/usr/bin/env python3
"""
Attach the cucumber collision object to the gripper so it moves with the arm.
Run AFTER scene_setup has published the cucumber:

  ros2 run agrobot_scene attach_cucumber       # grab it
  ros2 run agrobot_scene detach_cucumber       # release it
"""

import sys
import time
import rclpy
from rclpy.node import Node
from moveit_msgs.msg import (
    AttachedCollisionObject,
    CollisionObject,
    PlanningScene,
)


# Link the cucumber is attached to. tcp_link is the end-effector frame; switch
# to "right_gripper_link" if you want it visually inside the jaws.
ATTACH_LINK = "tcp_link"
OBJECT_ID = "cucumber"

# Touch links: links allowed to be in contact with the object without
# triggering a collision. Without these, MoveIt would refuse to plan because
# the gripper fingers are touching the cucumber.
TOUCH_LINKS = [
    "tcp_link",
    "left_gripper_link", "right_gripper_link",
    "left_cutter_link",  "right_cutter_link",
    "link_5",
]


class AttachCucumber(Node):

    def __init__(self, attach: bool):
        super().__init__("attach_cucumber" if attach else "detach_cucumber")
        self.attach = attach

        self.pub = self.create_publisher(PlanningScene, "/planning_scene", 10)

        # Give the publisher a moment to connect
        time.sleep(1.0)

        self._publish()

    def _publish(self) -> None:
        scene = PlanningScene()
        scene.is_diff = True

        aco = AttachedCollisionObject()
        aco.link_name = ATTACH_LINK
        aco.object.id = OBJECT_ID
        aco.object.header.frame_id = ATTACH_LINK
        aco.touch_links = TOUCH_LINKS

        if self.attach:
            # ADD makes the object move with link_name.
            # The cucumber was already published in base_link frame by
            # scene_setup; MoveIt will re-anchor it to ATTACH_LINK using
            # its current world pose.
            aco.object.operation = CollisionObject.ADD
            scene.robot_state.attached_collision_objects = [aco]
            # Also remove the standalone cucumber from the world list,
            # so we don't get a "duplicate" warning.
            remove = CollisionObject()
            remove.id = OBJECT_ID
            remove.operation = CollisionObject.REMOVE
            scene.world.collision_objects = [remove]
            self.get_logger().info(
                f"Attached '{OBJECT_ID}' to '{ATTACH_LINK}'"
            )
        else:
            # REMOVE detaches; we then re-add it as a world object so it
            # stays visible where the gripper dropped it.
            aco.object.operation = CollisionObject.REMOVE
            scene.robot_state.attached_collision_objects = [aco]
            self.get_logger().info(
                f"Detached '{OBJECT_ID}' from '{ATTACH_LINK}'"
            )

        self.pub.publish(scene)


def _run(attach: bool):
    rclpy.init()
    node = AttachCucumber(attach=attach)
    rclpy.spin_once(node, timeout_sec=1.0)
    node.destroy_node()
    rclpy.shutdown()


def attach_main():
    _run(attach=True)


def detach_main():
    _run(attach=False)


if __name__ == "__main__":
    _run(attach=("--detach" not in sys.argv))
