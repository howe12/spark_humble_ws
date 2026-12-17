# spark_gazebo

NXROBO Spark 的 Gazebo Classic 11 仿真包（ROS 2 Humble）。

## 内容

- `urdf/spark_gazebo.urdf.xacro`：仿真用 URDF，复用 `spark_description` 的车体、雷达和 D435 模型；
- `urdf/spark_base_sim.urdf`：把左右轮改成 `continuous` 关节，并加了前后两个低摩擦支撑球；
- `urdf` 中挂载 Gazebo 插件：差速驱动、轮子 joint_states、IMU、YDLIDAR G6、D435 彩色/深度；
- `worlds/spark_classroom.world`：默认教室场景；
- `worlds/spark_empty.world`：空场景，用于最小验证；
- `launch/spark_gazebo.launch.py`：启动 gzserver、robot_state_publisher、spawn_entity，可选 gzclient/RViz。

## 编译

```bash
cd ~/Music/spark_humble
source /opt/ros/humble/setup.bash
colcon build --packages-select spark_gazebo
source install/setup.bash
```

## 运行

默认启动（教室 + 无相机 + GUI + 起点 0,-4.2 + 朝 +Y）：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py
```

默认参数：

```text
world=spark_classroom.world
camera=false
gui=true
rviz=true
teleop=true
verbose=false
x=0.0 y=-4.2 yaw=1.5708
```

- `rviz=true`：打开机器人模型/TF 的 RViz
- `teleop=true`：打开 `teleop_twist_keyboard` 控制终端

需要 D435 时：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py camera:=true
```

不需要 GUI/RViz/控制终端时：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py gui:=false rviz:=false teleop:=false
```

带 Gazebo 客户端（需要显示环境）：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py gui:=true
```

使用 TurtleBot3 的室内房子场景：

```bash
ros2 launch spark_gazebo spark_gazebo.launch.py \
  world:=$(ros2 pkg prefix turtlebot3_gazebo)/share/turtlebot3_gazebo/worlds/turtlebot3_house.world
```

## 预期话题

| 话题 | 类型 | 说明 |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/Twist` | 差速驱动输入 |
| `/odom` | `nav_msgs/Odometry` | 里程计 |
| `/joint_states` | `sensor_msgs/JointState` | 左右轮关节 |
| `/scan` | `sensor_msgs/LaserScan` | YDLIDAR G6 模拟 |
| `/imu_data` | `sensor_msgs/Imu` | IMU |
| `/camera/color/image_raw` | `sensor_msgs/Image` | D435 彩色 |
| `/camera/aligned_depth_to_color/image_raw` | `sensor_msgs/Image` | 对齐深度 |
| `/camera/depth/color/points` | `sensor_msgs/PointCloud2` | 深度点云 |
| `/clock` | `rosgraph_msgs/Clock` | 仿真时间 |

## 验证

```bash
ros2 topic hz /scan
ros2 topic echo /odom --once
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist \
  "{linear: {x: 0.2}, angular: {z: 0.0}}"
ros2 topic echo /odom --once
```

## 说明

- 仿真时不要启动真实的 `spark_base`、相机或雷达驱动；
- 当前机械臂未加入仿真，`swiftpro` 的 `ros2_control` 仿真后续再加；
- 轮距来自 `SPARKBASE_AXLE_LENGTH=0.266`，轮径按车轮 DAE 网格量得约 0.068 m；
- 如果模型在场景里抖动或下陷，优先检查 world 的物理步长和轮子/ caster 的 `kp/kd`。

## 启动性能说明

Gazebo 首次启动慢，之前主要卡在机器人纹理加载：

- `spark_description` 的 4 张纹理原来是 `4000 × 4000`：
  - `0_stack_map1.png`
  - `stack_map1.png`
  - `camera.png`
  - `base.png`
- Ogre 日志显示单张 stack 纹理加载曾从 `16:08:09` 卡到 `16:10:35`；
- 已全部降为 `1024 × 1024`，原图备份在：

```text
/home/spark/spark_texture_backups_20261209/
```

清理旧 Gazebo 后，实测：

```text
/scan 可用：约 6.1 s
gzclient 进程：约 1.9 s
整屏可用：约 7 s
```

如果再次变慢，先看：

```bash
tail -30 ~/.gazebo/ogre.log
pgrep -af 'gzserver|gzclient|rviz2'
```

## Gazebo 初始视角

`worlds/spark_classroom.world` 已加入：

```xml
<gui fullscreen="0">
  <camera name="user_camera">
    <pose>0 -8 8 0 0.75 1.5708</pose>
    <view_controller>orbit</view_controller>
  </camera>
</gui>
```

含义：

```text
x=0, y=-8, z=8
roll=0, pitch=0.75, yaw=1.5708
```

如果 Gazebo 仍使用旧视角，退出 Gazebo 后删除/备份：

```bash
mv ~/.gazebo/gui.ini ~/.gazebo/gui.ini.bak
```

## 一键启动仿真 + SLAM

```bash
ros2 launch spark_gazebo slam_2d_with_sim.launch.py
```

默认：

```text
Gazebo 教室场景
slam_toolbox 2D
RViz 地图视图
teleop 终端
```

常用参数：

```bash
ros2 launch spark_gazebo slam_2d_with_sim.launch.py \
  gui:=false slam_rviz:=false teleop:=false \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world
```

参数说明：

| 参数 | 默认 | 作用 |
|---|---|---|
| `slam_rviz` | `true` | SLAM 地图视图 RViz（用 `nav2_classroom.rviz`） |
| `rviz` | `false` | 机器人模型 / TF 的 RViz（来自 `spark_gazebo.launch.py`），要才开 |
| `gui` | `false` | gzclient 图形界面 |
| `teleop` | `true` | 键盘遥控终端 |
| `camera` | `false` | 仿真 D435 深度相机 |

> ⚠️ `rviz` 和 `slam_rviz` 是**两个不同的 RViz**：前者看机器人模型和 TF（`spark_description/rviz/urdf.rviz`），
> 后者看 SLAM 地图（`spark_gazebo/rviz/nav2_classroom.rviz`）。默认只开 `slam_rviz`。

启动后检查：

```bash
ros2 node list | grep -E 'slam|gazebo'
ros2 topic hz /scan
ros2 topic echo /map --once
```

然后运行：

```bash
ros2 run spark_gazebo drive_classroom_loop.py
```

## 崩溃排查：gzserver 退出码对照

`gzserver` 异常退出时，先看退出码，它们含义完全不同：

| 退出码 | 含义 | 处理 |
|---|---|---|
| `-11` | **ODE 物理引擎 segfault**（真崩溃） | 已用 box collision 修复，见下 |
| `255` | **Gazebo master 端口 11345 被占** | 上一个 launch 的 gzserver 还活着；先跑 `./kill_sim.sh` 再重启 |
| `-9` | 进程被 SIGKILL（通常是被后续启动挤掉） | 同 255，先清理残留 |

快速确认端口占用：

```bash
ss -lnt | grep 11345
```

**不要同时跑多个 `ros2 launch spark_gazebo`**，后起的 gzserver 会直接 255。

### mesh collision → box（修复 -11 segfault）

Gazebo Classic 11 的 ODE 物理引擎在处理 mesh 碰撞体时会偶发 segfault：

```text
# /var/log/kern.log
gzserver[...]: segfault at ... in libgazebo_ode.so.11.10.2
```

处理方式：仿真侧所有 mesh collision 换成 box/cylinder/sphere。

- `urdf/stack_sim.urdf`（仿真专用）：`spark_stack` 的 collision 用 box
- `urdf/lidar_sim.urdf`：`lidar_link` 的 collision 用 box
- `spark_description` 里的真机 `spark_stack.urdf` **保持原样**（真机用 mesh collision）

⚠️ **不要用「整个 DAE 的 AABB 一个实心 box」代替 mesh** —— 那会把仿真激光封在躯干内部。

激光原点 = `base_link` z = 0.08（lidar_link_joint）+ 0.03172（laser_joint）= **0.11172 m**，
而躯干实心 box 在 base_link 占 z ∈ [0.071, 0.678] → 激光原点严格在盒内，
`/scan` 全部落在 0.13~0.20 m，`/map` 只剩 **6×5 格（0.30×0.25 m）** —— 那是机器人自己的内腔，不是房间。

正确做法是 **per-part 凸 box**：用脚本从 DAE 自动拆分（86 零件 → 36 box，镂空率 95.6%，
720 束激光 94.2% 方位畅通），既避开 trimesh 的 -11 segfault，又保留 mesh 时代的镂空结构。

```bash
cd ~/Music/spark_humble
python3 src/spark_gazebo/scripts/gen_stack_collision.py   # 打印 per-part box 列表
```

改完重新编译并确认生效：

```bash
colcon build --packages-select spark_gazebo
source install/setup.bash
xacro install/spark_gazebo/share/spark_gazebo/urdf/spark_gazebo.urdf.xacro \
  camera:=false | grep -c '<mesh'   # 期望 0
```
