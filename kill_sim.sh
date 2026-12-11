#!/usr/bin/env bash
# Stop the Spark simulation and all ROS 2 nodes by default.
# Usage:
#   ./kill_sim.sh              # Gazebo + RViz + teleop + Nav2 + all ROS nodes
#   ./kill_sim.sh --sim-only   # only Gazebo core, keep other ROS nodes
set -u

MODE="${1:-all}"

echo "[kill_sim] stopping Spark simulation and ROS nodes (mode: $MODE)..."

# Ask the ROS daemon to stop cleanly first (it may not be running).
if [ -x /opt/ros/humble/bin/ros2 ]; then
  /opt/ros/humble/bin/ros2 daemon stop >/dev/null 2>&1 || true
fi

# Gazebo core and GUI.
pkill -INT -x gzclient 2>/dev/null || true
pkill -INT -x gzserver 2>/dev/null || true
pkill -INT -x robot_state_publisher 2>/dev/null || true

if [ "$MODE" = "all" ]; then
  # All ROS 2 launch files, Nav2, RViz, teleop, nodes, CLI tools.
  pkill -INT -f "/opt/ros/humble/lib/" 2>/dev/null || true
  pkill -INT -f "ros2 launch" 2>/dev/null || true
  pkill -INT -f "ros2 run" 2>/dev/null || true
else
  # Sim-only: just the launch/spawn helpers.
  pkill -INT -f "ros2 launch spark_gazebo" 2>/dev/null || true
  pkill -INT -f "spawn_entity.py" 2>/dev/null || true
fi

sleep 3

# Force remaining processes.
for name in gzclient gzserver robot_state_publisher; do
  if pgrep -x "$name" >/dev/null 2>&1; then
    echo "[kill_sim] force stopping $name"
    pkill -9 -x "$name" 2>/dev/null || true
  fi
done

if [ "$MODE" = "all" ]; then
  pkill -9 -f "/opt/ros/humble/lib/" 2>/dev/null || true
  pkill -9 -f "ros2 launch" 2>/dev/null || true
  pkill -9 -f "ros2 run" 2>/dev/null || true
else
  pkill -9 -f "ros2 launch spark_gazebo" 2>/dev/null || true
  pkill -9 -f "spawn_entity.py" 2>/dev/null || true
fi

sleep 1

if ss -lntp 2>/dev/null | grep -q ":11345"; then
  echo "[kill_sim] WARNING: Gazebo master port 11345 is still in use:"
  ss -lntp 2>/dev/null | grep ":11345"
  echo "[kill_sim] Check with: pgrep -af gzserver"
else
  echo "[kill_sim] port 11345 is free"
fi

if pgrep -x gzserver >/dev/null 2>&1; then
  echo "[kill_sim] WARNING: gzserver is still running:"
  pgrep -af gzserver
else
  echo "[kill_sim] gzserver stopped"
fi

if [ "$MODE" = "all" ]; then
  echo "[kill_sim] all ROS 2 nodes stopped (except VNC/editor/SSH)"
else
  echo "[kill_sim] sim-only mode: other ROS nodes were not touched"
fi
