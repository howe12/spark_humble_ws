# Spark 仿真避障导航课程：学生版与教师版

本目录用于课程教学：

- `student/`：优化前的基线版本，交给学生分析和改进；
- `teacher/`：当前优化后的参考版本，供教师演示和对照；
- `apply_version.sh`：把某一版本应用到 `spark_gazebo` 并编译。

## 目录结构

```text
course/
├── student/                 学生基线
│   ├── urdf/                旧雷达高度/质量/caster 参数
│   ├── config/              旧 Nav2 参数
│   ├── maps/                classroom_2d（高雷达地图）
│   └── launch/              学生版 Nav2 launch
├── teacher/                 教师参考版
│   ├── urdf/                当前优化结构
│   ├── config/              当前 Nav2 参数
│   ├── maps/                classroom_low_lidar
│   ├── launch/              教师版 Nav2 launch
│   ├── rviz/                RViz 配置
│   └── behavior_trees/      平滑行为树
├── apply_version.sh
├── student/TASK.md          学生任务书
└── teacher/SOLUTION.md      教师参考答案
```

## 两套版本的核心差异

| 项目 | 学生版 | 教师版 |
|---|---|---|
| 雷达高度 | 0.70 m | 0.08 m（扫描平面约 0.122 m） |
| 地图 | classroom_2d（高雷达） | classroom_low_lidar（低雷达） |
| 底盘质量 | 0.001 kg | 1.5 kg |
| 质心 z | 0 | 0.015 m |
| caster | z=0.004 m，离地 | z=0.000 m，接触地面 |
| caster 接触 | kp=100000, kd=10, mu=0 | kp=50000, kd=50, mu=0 |
| 轮子 damping | 0.02 | 0.02（试过 0.10，会导致转弯失败） |
| 轮端加速度 | 0.6 | 0.3 |
| inflation | 0.22 | 0.30 |
| cost_scaling | 3.0 | 1.8 |
| BaseObstacle.scale | 0.02 | 0.05 |
| 纵向加速度 | 2.5 | 0.5 |
| 规划器 | NavFn | NavFn |
| 平滑 | 默认行为树 | SmoothPath + PartialSmoother |

## 使用方法

在 `src/spark_gazebo` 下执行：

```bash
cd ~/Music/spark_humble/src/spark_gazebo
bash course/apply_version.sh student
# 或
bash course/apply_version.sh teacher
```

脚本会：

1. 备份当前 `urdf/config/launch/maps/rviz/behavior_trees`；
2. 复制对应版本；
3. 编译 `spark_gazebo`（教师版同时编译 `spark_nav_planner`）。

启动示例：

```bash
# 终端 1
ros2 launch spark_gazebo spark_gazebo.launch.py \
  gui:=false camera:=false \
  x:=0.0 y:=-4.2 yaw:=1.5708 \
  world:=$(ros2 pkg prefix spark_gazebo)/share/spark_gazebo/worlds/spark_classroom.world

# 终端 2
ros2 launch spark_gazebo nav2_classroom.launch.py rviz:=true

# 终端 3
ros2 run spark_gazebo nav2_classroom_goal.py
```

> 注意：两套版本共用同一个 `spark_gazebo` 目录，切换版本后必须重新编译并重启 Gazebo/Nav2。

## 建议的课程指标

### 行走稳定性

- 直线/阶跃/斜坡时前后俯仰（可用顶部 IMU 或侧视视频）；
- 是否出现明显点头、抖动；
- 是否能在 caster 支撑下稳定行驶。

### 导航效果

- 4 段目标成功率；
- 单段耗时；
- `Collision Ahead` / `Goal failed` / `No valid trajectories` 次数；
- 路径到桌角的最小间距；
- 是否能在返回段稳定通过。

## 课程目标

学生需要从 `student/` 基线出发，解释并改进：

1. 转弯碰撞；
2. 前后晃动；
3. 导航成功率与效率的平衡；
4. 关键参数的副作用。

教师版 `teacher/` 是参考结果，不要求学生完全复刻参数，而是要求给出可复现的实验和合理解释。
