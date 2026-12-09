# spark_gazebo SLAM

## 2D SLAM (slam_toolbox)

```bash
# terminal 1: simulation
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=false x:=0.0 y:=-4.2 yaw:=1.5708 \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world

# terminal 2: 2D SLAM
ros2 launch spark_gazebo slam_2d.launch.py

# terminal 3: drive one classroom loop
ros2 run spark_gazebo drive_classroom_loop.py

# save
ros2 run spark_gazebo save_2d_map.sh
```

Output: `maps/classroom_2d.pgm` + `.yaml`.


## Cartographer 2D

```bash
# terminal 1: simulation (camera not required)
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=false x:=0.0 y:=-4.2 yaw:=1.5708 \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world

# terminal 2: Cartographer
ros2 launch spark_gazebo cartographer_2d.launch.py

# terminal 3: same classroom loop
ros2 run spark_gazebo drive_classroom_loop.py

# save occupancy grid
ros2 run nav2_map_server map_saver_cli \
  -f maps/classroom_cartographer_2d -t /map

# save Cartographer state (optional)
ros2 service call /write_state cartographer_ros_msgs/srv/WriteState \
  "{filename: '$HOME/Music/spark_humble/src/spark_gazebo/maps/classroom_cartographer.pbstream'}"
```

Outputs:
- `maps/classroom_cartographer_2d.pgm/.yaml`
- `maps/classroom_cartographer.pbstream`

> Cartographer's map frame is rotated 90 degrees relative to slam_toolbox's map;
> rotate the image when making a side-by-side comparison.

## RTAB-Map (RGB-D + scan)

```bash
# camera must be enabled
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=true x:=0.0 y:=-4.2 yaw:=1.5708 \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world

ros2 launch spark_gazebo slam_rtabmap.launch.py
ros2 run spark_gazebo drive_classroom_loop.py
ros2 run spark_gazebo save_rtabmap.sh
ros2 run nav2_map_server map_saver_cli -f maps/classroom_rtabmap_2d -t /map
```

Outputs:
- `maps/classroom_rtabmap.db` — RTAB-Map 3D database
- `maps/classroom_rtabmap_2d.pgm/.yaml` — projected occupancy grid
- optional: `rtabmap-export --cloud ...` to export `.ply`

## Notes

- The simulated lidar is mounted at `z=0.08 m` above `base_link`
  (just above the wheel axle line, below the stack mesh), so it has a clear 360° view.
  Earlier maps were recorded with the lidar at `z=0.70 m`; the current Nav2 map is
  `maps/classroom_low_lidar.yaml`, rebuilt at the low mounting height.
- Use the CPU `ray` sensor on this host; `gpu_ray` returns all-inf ranges.
- For RTAB-Map, use `camera:=true`; without D435 there is no RGB-D input.
- RTAB-Map is configured for a clean planar 2D grid:
  `Reg/Strategy=1` (ICP), `Reg/Force3DoF=true`,
  `Grid/FromDepth=false` (2D grid from `/scan`), `RGBD/OptimizeMaxError=4`.
  This removes the double-wall ghosting seen with depth projection.
