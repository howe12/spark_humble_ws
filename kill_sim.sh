#!/usr/bin/env bash
# Safely stop only the Spark Gazebo simulation stack.
# It does NOT kill Nav2, RViz, VNC, editors, or other ROS nodes.
set -u

echo "[kill_sim] stopping Spark Gazebo simulation..."

# Prefer graceful SIGINT first.
pkill -INT -x gzclient 2>/dev/null || true
pkill -INT -x gzserver 2>/dev/null || true
pkill -INT -x robot_state_publisher 2>/dev/null || true
pkill -INT -f "spawn_entity.py" 2>/dev/null || true
pkill -INT -f "ros2 launch spark_gazebo" 2>/dev/null || true

sleep 2

# Force only if still alive.
for name in gzclient gzserver robot_state_publisher; do
  if pgrep -x "$name" >/dev/null 2>&1; then
    echo "[kill_sim] force stopping $name"
    pkill -9 -x "$name" 2>/dev/null || true
  fi
done
pkill -9 -f "spawn_entity.py" 2>/dev/null || true
pkill -9 -f "ros2 launch spark_gazebo" 2>/dev/null || true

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

echo "[kill_sim] done. Nav2/RViz/VNC were not touched."
