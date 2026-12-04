from pathlib import Path

from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    lidar_dir = Path(__file__).resolve().parent
    return LaunchDescription([
        Node(
            package="ros_gz_bridge",
            executable="parameter_bridge",
            name="lidar_bridge",
            parameters=[{"config_file": str(lidar_dir / "bridge.yaml")}],
        ),
        Node(
            package="tf2_ros",
            executable="static_transform_publisher",
            name="lidar_mount_tf",
            arguments=[
                "--z", "0.16", "--frame-id", "base_link", "--child-frame-id", "lidar_link",
            ],
        ),
        Node(
            package="rviz2",
            executable="rviz2",
            arguments=["-d", str(lidar_dir / "lidar.rviz")],
        ),
    ])
