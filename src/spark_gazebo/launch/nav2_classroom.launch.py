import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from nav2_common.launch import RewrittenYaml


def generate_launch_description():
    pkg_share = get_package_share_directory('spark_gazebo')
    nav2_share = get_package_share_directory('nav2_bringup')

    map_yaml = os.path.join(pkg_share, 'maps', 'classroom_low_lidar.yaml')
    params_file = os.path.join(pkg_share, 'config', 'nav2_params.yaml')
    rviz_config = os.path.join(pkg_share, 'rviz', 'nav2_classroom.rviz')
    bt_xml = os.path.join(pkg_share, 'behavior_trees', 'navigate_to_pose_smoothed.xml')

    configured_params = RewrittenYaml(
        source_file=params_file,
        root_key='',
        param_rewrites={'default_nav_to_pose_bt_xml': bt_xml},
        convert_types=True,
    )

    rviz = LaunchConfiguration('rviz')

    declare_rviz = DeclareLaunchArgument(
        'rviz', default_value='false', description='Start RViz2')

    bringup = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_share, 'launch', 'bringup_launch.py')),
        launch_arguments={
            'slam': 'False',
            'map': map_yaml,
            'params_file': configured_params,
            'use_sim_time': 'true',
            'autostart': 'true',
            'use_composition': 'False',
        }.items(),
    )

    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        arguments=['-d', rviz_config],
        parameters=[{'use_sim_time': True}],
        condition=IfCondition(rviz),
    )

    return LaunchDescription([declare_rviz, bringup, rviz_node])
