"""Start Gazebo and slam_toolbox together.

This is a convenience wrapper; the individual launches remain available.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterValue


def generate_launch_description():
    pkg_share = get_package_share_directory('spark_gazebo')
    spark_launch = os.path.join(pkg_share, 'launch', 'spark_gazebo.launch.py')
    slam_launch = os.path.join(pkg_share, 'launch', 'slam_2d.launch.py')
    rviz_config = os.path.join(pkg_share, 'rviz', 'nav2_classroom.rviz')
    default_world = os.path.join(pkg_share, 'worlds', 'spark_classroom.world')

    world = LaunchConfiguration('world')
    gui = LaunchConfiguration('gui')
    slam_rviz_enabled = LaunchConfiguration('slam_rviz')
    robot_rviz = LaunchConfiguration('rviz')
    teleop = LaunchConfiguration('teleop')
    camera = LaunchConfiguration('camera')
    verbose = LaunchConfiguration('verbose')
    x = LaunchConfiguration('x')
    y = LaunchConfiguration('y')
    yaw = LaunchConfiguration('yaw')

    declared_arguments = [
        DeclareLaunchArgument('world', default_value=default_world,
                              description='Gazebo world file'),
        DeclareLaunchArgument('gui', default_value='false',
                              description='Start gzclient'),
        DeclareLaunchArgument('slam_rviz', default_value='true',
                              description='Start RViz with the SLAM map view'),
        DeclareLaunchArgument('rviz', default_value='false',
                              description='Also start RViz2 with the robot model/TF '
                                          '(from spark_gazebo.launch.py)'),
        DeclareLaunchArgument('teleop', default_value='true',
                              description='Open a keyboard teleop terminal'),
        DeclareLaunchArgument('camera', default_value='false',
                              description='Enable simulated D435'),
        DeclareLaunchArgument('verbose', default_value='false',
                              description='Run gzserver with --verbose'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='-4.2'),
        DeclareLaunchArgument('yaw', default_value='1.5708'),
    ]

    sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(spark_launch),
        launch_arguments={
            'world': world,
            'gui': gui,
            'rviz': robot_rviz,  # SLAM map RViz is started separately below
            'teleop': teleop,
            'camera': camera,
            'verbose': verbose,
            'x': x,
            'y': y,
            'yaw': yaw,
        }.items(),
    )

    slam = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(slam_launch),
    )

    slam_rviz = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        output='screen',
        condition=IfCondition(slam_rviz_enabled),
        arguments=['-d', rviz_config],
        parameters=[{'use_sim_time': ParameterValue(True, value_type=bool)}],
    )

    return LaunchDescription(declared_arguments + [sim, slam, slam_rviz])
