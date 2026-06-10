import os
import subprocess
import tempfile
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess, TimerAction
from launch_ros.actions import Node


# Pin base_link this high above world origin so it sits on the table top,
# matching scene_setup.py / agrobot.urdf.xacro.
BASE_HEIGHT = 0.75


def generate_launch_description():
    # Kill any leftover Gazebo server/client processes before starting
    subprocess.run(['pkill', '-9', '-x', 'gzserver'], capture_output=True)
    subprocess.run(['pkill', '-9', '-x', 'gzclient'], capture_output=True)

    pkg = get_package_share_directory('agrobot_description')
    urdf_file = os.path.join(pkg, 'urdf', 'final_arm_gazebo.urdf')
    world_file = os.path.join(pkg, 'worlds', 'agrobot.world')

    with open(urdf_file, 'r') as f:
        robot_desc = f.read()

    # Gazebo Classic mis-resolves `package://agrobot_description/...` as
    # `model://agrobot_description/...` and then tries to fetch from the
    # model database (which fails / hangs). Pre-substitute to an absolute
    # file:// URI so no URI resolution is needed.
    pkg_prefix = 'package://agrobot_description/'
    file_prefix = f'file://{pkg}/'
    spawn_desc = robot_desc.replace(pkg_prefix, file_prefix)

    # Inject the world anchor. The URDF file itself doesn't carry one so the
    # moveit xacro (which adds its own) can include the file cleanly.
    world_anchor = (
        '<link name="world"/>\n'
        '  <joint name="world_to_base" type="fixed">\n'
        '    <parent link="world"/>\n'
        '    <child link="base_link"/>\n'
        f'    <origin xyz="0 0 {BASE_HEIGHT}" rpy="0 0 0"/>\n'
        '  </joint>\n'
    )
    spawn_desc = spawn_desc.replace(
        '<robot\n  name="agrobot">',
        '<robot name="agrobot">\n  ' + world_anchor,
        1,
    )

    resolved_urdf = os.path.join(
        tempfile.gettempdir(), 'agrobot_gazebo_resolved.urdf'
    )
    with open(resolved_urdf, 'w') as f:
        f.write(spawn_desc)

    gz_env = {
        # Force X11 — OGRE/gzclient hangs on Wayland.
        'QT_QPA_PLATFORM': 'xcb',
    }

    gazebo = ExecuteProcess(
        cmd=['gazebo', '--verbose', world_file, '-s', 'libgazebo_ros_factory.so'],
        output='screen',
        additional_env=gz_env,
    )

    rsp = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        # robot_state_publisher understands package:// natively, so pass the
        # un-resolved URDF here (it's the one TF / RViz / MoveIt see).
        parameters=[{'robot_description': robot_desc}],
        output='screen'
    )

    # -J flags pre-set joint angles before physics runs. Matches the SRDF
    # "grading" pose — a gravity-stable folded configuration. The all-zero
    # "rest" pose has a 29 cm horizontal lever on link_2 and would flop
    # immediately under gravity.
    spawn = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-file', resolved_urdf,
            '-entity', 'agrobot_arm',
            '-J', 'joint_1', '0',
            '-J', 'joint_2', '1.6057',
            '-J', 'joint_3', '-1.6232',
            '-J', 'joint_4', '-1.4661',
            '-J', 'joint_5', '0',
            '-J', 'tcp_joint', '0',
        ],
        output='screen'
    )

    return LaunchDescription([
        gazebo,
        rsp,
        # Wait for Gazebo to finish loading the world before spawning.
        TimerAction(period=5.0, actions=[spawn]),
    ])
