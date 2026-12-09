cmake_minimum_required(VERSION 3.8)
project(spark_gazebo)

find_package(ament_cmake REQUIRED)

install(DIRECTORY
  launch
  urdf
  worlds
  models
  config
  scripts
  rviz
  behavior_trees
  DESTINATION share/${PROJECT_NAME}
)

install(FILES
  maps/classroom_2d.pgm
  maps/classroom_2d.yaml
  maps/classroom_low_lidar.pgm
  maps/classroom_low_lidar.yaml
  maps/classroom_cartographer_2d.pgm
  maps/classroom_cartographer_2d.yaml
  DESTINATION share/${PROJECT_NAME}/maps
)

install(PROGRAMS
  scripts/save_2d_map.sh
  scripts/save_rtabmap.sh
  scripts/drive_classroom_loop.py
  scripts/nav2_classroom_goal.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
