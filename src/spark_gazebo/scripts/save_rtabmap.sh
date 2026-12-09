#!/bin/bash
set -e
MAP_DIR="${1:-$HOME/Music/spark_humble/src/spark_gazebo/maps}"
DB="${2:-$HOME/.ros/rtabmap_classroom.db}"
mkdir -p "$MAP_DIR"
if [ ! -f "$DB" ]; then
  echo "database not found: $DB" >&2
  exit 1
fi
cp "$DB" "$MAP_DIR/classroom_rtabmap.db"
echo "saved: $MAP_DIR/classroom_rtabmap.db"
