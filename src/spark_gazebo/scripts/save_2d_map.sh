#!/bin/bash
set -e
MAP_DIR="${1:-$HOME/Music/spark_humble/src/spark_gazebo/maps}"
NAME="${2:-classroom_2d}"
mkdir -p "$MAP_DIR"
ros2 run nav2_map_server map_saver_cli -f "$MAP_DIR/$NAME" -t /map
echo "saved: $MAP_DIR/$NAME.pgm / .yaml"
