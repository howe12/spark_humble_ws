import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('spark_gazebo')
    params = os.path.join(pkg_share, 'config', 'rtabmap_3d.yaml')

    rtabmap = Node(
        package='rtabmap_slam',
        executable='rtabmap',
        name='rtabmap',
        output='screen',
        parameters=[params],
        arguments=['--delete_db_on_start'],
        remappings=[
            ('rgb/image', '/camera/color/image_raw'),
            ('rgb/camera_info', '/camera/color/camera_info'),
            ('depth/image', '/camera/aligned_depth_to_color/image_raw'),
            ('depth/camera_info', '/camera/aligned_depth_to_color/camera_info'),
            ('scan', '/scan'),
            ('odom', '/odom'),
        ],
    )

    return LaunchDescription([rtabmap])
