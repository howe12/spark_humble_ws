import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription, SetEnvironmentVariable
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.descriptions import ParameterValue


def generate_launch_description():
    pkg_share = get_package_share_directory('spark_gazebo')
    gazebo_ros_share = get_package_share_directory('gazebo_ros')

    xacro_file = os.path.join(pkg_share, 'urdf', 'spark_gazebo.urdf.xacro')
    default_world = os.path.join(pkg_share, 'worlds', 'spark_classroom.world')
    rviz_config = os.path.join(get_package_share_directory('spark_description'), 'rviz', 'urdf.rviz')

    world = LaunchConfiguration('world')
    gui = LaunchConfiguration('gui')
    rviz = LaunchConfiguration('rviz')
    teleop = LaunchConfiguration('teleop')
    verbose = LaunchConfiguration('verbose')
    use_sim_time = LaunchConfiguration('use_sim_time')
    x = LaunchConfiguration('x')
    y = LaunchConfiguration('y')
    z = LaunchConfiguration('z')
    yaw = LaunchConfiguration('yaw')

    camera = LaunchConfiguration('camera')
    robot_description = ParameterValue(
        Command(['xacro ', xacro_file, ' camera:=', camera]), value_type=str)

    declared_arguments = [
        DeclareLaunchArgument('camera', default_value='false',
                              description='Enable simulated D435 depth camera'),
        DeclareLaunchArgument('world', default_value=default_world,
                              description='Gazebo world file (absolute path)'),
        DeclareLaunchArgument('gui', default_value='true',
                              description='Start gzclient'),
        DeclareLaunchArgument('rviz', default_value='true',
                              description='Start RViz2 with robot model/TF'),
        DeclareLaunchArgument('teleop', default_value='true',
                              description='Open a keyboard teleop terminal'),
        DeclareLaunchArgument('verbose', default_value='false',
                              description='Run gzserver with --verbose'),
        DeclareLaunchArgument('use_sim_time', default_value='true',
                              description='Use Gazebo /clock'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='-4.2'),
        DeclareLaunchArgument('z', default_value='0.02'),
        DeclareLaunchArgument('yaw', default_value='1.5708',
                              description='Initial yaw of the robot (rad, default facing +Y)'),
    ]

    gzserver = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gazebo_ros_share, 'launch', 'gzserver.launch.py')),
        launch_arguments={
            'world': world,
            'verbose': verbose,
        }.items(),
    )

    gzclient = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(gazebo_ros_share, 'launch', 'gzclient.launch.py')),
        condition=IfCondition(gui),
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': ParameterValue(use_sim_time, value_type=bool),
        }],
    )

    spawn_entity = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        output='screen',
        arguments=[
            '-topic', 'robot_description',
            '-entity', 'spark',
            '-x', x, '-y', y, '-z', z, '-Y', yaw,
            '-timeout', '60.0',
        ],
    )

    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        output='screen',
        condition=IfCondition(rviz),
        parameters=[{'use_sim_time': ParameterValue(use_sim_time, value_type=bool)}],
        arguments=['-d', rviz_config],
    )

    models_dir = os.path.join(pkg_share, 'models')
    gazebo_model_path = models_dir
    if os.environ.get('GAZEBO_MODEL_PATH'):
        gazebo_model_path += os.pathsep + os.environ['GAZEBO_MODEL_PATH']
    set_model_path = SetEnvironmentVariable('GAZEBO_MODEL_PATH', gazebo_model_path)

    teleop_terminal = ExecuteProcess(
        cmd=[
            'gnome-terminal', '--window', '--title=Spark Teleop', '--',
            'bash', '-lc',
            'exec ros2 run teleop_twist_keyboard teleop_twist_keyboard',
        ],
        output='screen',
        condition=IfCondition(teleop),
    )

    return LaunchDescription(declared_arguments + [
        set_model_path,
        gzserver,
        gzclient,
        teleop_terminal,
        robot_state_publisher,
        spawn_entity,
        rviz_node,
    ])
