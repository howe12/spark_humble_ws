# Spark 仿真工程校验菜单

更新时间：2026-12-12  
范围：`spark_gazebo` + `spark_nav_planner`  
用途：按模块逐项测试、记录结果、判断是否可以进入课程/演示。

## 0. 测试前统一清理

```bash
cd ~/Music/spark_humble
./kill_sim.sh
```

确认：

```bash
pgrep -x gzserver || echo NO_GZSERVER
ss -lntp | grep 11345 || echo NO_MASTER
```

`kill_sim.sh` 会关闭 Gazebo、RViz、teleop、Nav2 和所有 ROS 2 节点；不会关 Sunshine/VNC。

## 1. 启动与传感器

### 1.1 默认教室启动

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py
```

默认包含：

```text
Gazebo GUI
教室 world
RViz
teleop 终端
机器人起点 (0, -4.2)，朝 +Y
```

### 1.2 轻量启动（推荐工程测试）

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false rviz:=false teleop:=false
```

检查：

```bash
ros2 topic list | grep -E 'scan|odom|imu|clock|joint_states'
ros2 topic hz /scan
ros2 topic hz /odom
ros2 topic hz /imu_data
```

预期：

```text
/scan         约 10 Hz
/odom         约 50 Hz
/imu_data     约 100 Hz
/joint_states 持续发布
/clock        仿真时间
```

### 1.3 D435 相机

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=true rviz:=false teleop:=false
```

检查：

```bash
ros2 topic list | grep camera
ros2 topic hz /camera/color/image_raw
ros2 topic hz /camera/aligned_depth_to_color/image_raw
```

预期：

```text
/camera/color/image_raw
/camera/aligned_depth_to_color/image_raw
/camera/depth/color/points
```

## 2. 机器人控制

### 2.1 键盘 teleop

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

或直接用默认 launch 自动打开的 teleop 终端。

检查：

```bash
ros2 topic echo /cmd_vel
ros2 topic echo /odom --once
```

预期：

```text
按键后 /cmd_vel 有 linear/angular
/odom 位置和朝向变化
```

### 2.2 直接发速度

```bash
ros2 topic pub --rate 10 /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.08}, angular: {z: 0.0}}"
```

停止：

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.0}, angular: {z: 0.0}}"
```

## 3. TF 与坐标系

```bash
ros2 run tf2_ros tf2_echo base_footprint laser_frame
ros2 run tf2_ros tf2_echo base_link camera_bottom_screw_frame
ros2 run tf2_tools view_frames
```

预期：

```text
base_footprint → base_link
base_link → laser_frame
base_link → camera_bottom_screw_frame
odom → base_footprint
```

当前关键几何：

```text
laser_frame z ≈ 0.122 m
camera_bottom_screw_frame z ≈ 0.630 m
```

## 4. Nav2 四点导航

### 4.1 启动 Nav2

```bash
ros2 launch spark_gazebo nav2_classroom.launch.py rviz:=true
```

检查 lifecycle：

```bash
ros2 lifecycle get /map_server
ros2 lifecycle get /amcl
ros2 lifecycle get /planner_server
ros2 lifecycle get /controller_server
ros2 lifecycle get /bt_navigator
```

预期：

```text
active [3]
```

### 4.2 跑四点

```bash
ros2 run spark_gazebo nav2_classroom_goal.py
```

四个目标：

```text
(2.9, 3.0)
(0.0, 3.0)
(2.9, -4.2)
(0.0, -4.2)
```

记录：

```text
每段 SUCCEEDED / FAILED
总耗时
是否有 Collision Ahead
是否有 No valid trajectories
是否有 Failed to make progress
```

### 4.3 Nav2 话题检查

```bash
ros2 topic hz /plan
ros2 topic hz /local_costmap/costmap
ros2 topic echo /amcl_pose --once
```

## 5. SLAM

### 5.0 一键启动仿真 + SLAM

```bash
ros2 launch spark_gazebo slam_2d_with_sim.launch.py
```

默认启动 Gazebo 教室、slam_toolbox、RViz 地图视图和 teleop。  
不需要 RViz 时：

```bash
ros2 launch spark_gazebo slam_2d_with_sim.launch.py \
  gui:=false slam_rviz:=false teleop:=false
```

想同时看机器人模型 / TF（另一个 RViz）时加 `rviz:=true`：

```bash
ros2 launch spark_gazebo slam_2d_with_sim.launch.py rviz:=true
```

启动后直接运行：

```bash
ros2 run spark_gazebo drive_classroom_loop.py
```

下面是分开启动的方式，便于单独排查。

### 5.1 slam_toolbox 2D

终端 1：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=false rviz:=false teleop:=false \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world
```

终端 2：

```bash
ros2 launch spark_gazebo slam_2d.launch.py
```

终端 3：

```bash
ros2 run spark_gazebo drive_classroom_loop.py
```

保存：

```bash
ros2 run spark_gazebo save_2d_map.sh
```

默认输出：

```text
maps/classroom_2d.pgm
maps/classroom_2d.yaml
```

### 5.2 Cartographer 2D

```bash
ros2 launch spark_gazebo cartographer_2d.launch.py
ros2 run spark_gazebo drive_classroom_loop.py
```

保存：

```bash
ros2 run nav2_map_server map_saver_cli \
  -f maps/classroom_cartographer_2d -t /map
```

### 5.3 RTAB-Map

必须开相机：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=true rviz:=false teleop:=false \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world
```

```bash
ros2 launch spark_gazebo slam_rtabmap.launch.py
ros2 run spark_gazebo drive_classroom_loop.py
ros2 run spark_gazebo save_rtabmap.sh
```

## 6. 多场景

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false rviz:=false teleop:=false \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_empty.world
```

可选 world：

```text
spark_empty.world
spark_room.world
spark_demo.world
spark_house.world
spark_classroom.world
spark_classroom_nocam.world
```

`spark_house.world` 依赖外部 `turtlebot3_house` 模型。

## 7. 课程学生版 / 教师版

### 切到学生基线

```bash
cd ~/Music/spark_humble/src/spark_gazebo
bash course/apply_version.sh student
```

预期：

```text
高雷达 + classroom_2d
caster 离地
旧 Nav2 参数
用于学生优化
```

### 切回教师版

```bash
bash course/apply_version.sh teacher
```

预期：

```text
低雷达 + classroom_low_lidar
caster 着地
当前验证参数
```

切换后必须重启 Gazebo/Nav2。

## 8. 性能与负载

```bash
gz stats -p
ps -eo pid,pcpu,pmem,rss,args | grep -E '[g]zserver|[g]zclient|[r]viz2'
free -h
```

重点观察：

```text
real-time factor
gzserver CPU
gzclient CPU
RViz CPU
内存是否触发 swap
```

已知：

```text
完整教室 + GUI + RViz：gzserver 接近 1 核，gzclient 约 0.7 核，RViz 约 0.3 核
nocam world：gzserver 明显下降
```

## 9. 建议的工程验收顺序

```text
P0-1 默认/轻量启动
P0-2 /scan /odom /imu /clock
P0-3 TF
P0-4 teleop
P0-5 Nav2 四点
P1-1 slam_toolbox
P1-2 Cartographer
P1-3 RTAB-Map
P2-1 多场景
P2-2 学生版/教师版切换
P2-3 性能对比
```

## 10. 记录表

每次测试至少记录：

```text
测试日期：
代码版本/commit：
启动命令：
world：
是否 camera：
Nav2 四段结果：
失败日志：
CPU/内存：
视频/截图路径：
测试人：
```

## 11. 当前状态提示

```text
默认启动：已配置
教师版四点导航：此前已验证，可复测
学生版：仅启动级验证，完整四点未跑
SLAM/Cartographer/RTAB：脚本齐全，建议逐项复测
自定义 planner：插件存在，但当前 teacher 配置使用 NavFn
```
