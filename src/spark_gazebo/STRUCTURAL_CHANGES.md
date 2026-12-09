# Spark 仿真结构与导航参数修改记录

日期：2026-12-09  
工作区：`~/Music/spark_humble`

## 1. 激光雷达高度

文件：`urdf/lidar_sim.urdf`

```xml
<!-- 原：0.70 m -->
<!-- 现：0.08 m -->
<joint name="lidar_link_joint" type="fixed">
  <origin xyz="0 0 0.08" rpy="0 0 0"/>
</joint>
```

- `laser_frame` 实际高度约 **0.122 m**。
- 因为原地图在 0.70 m 高度建立，已重建低高度地图：
  - `maps/classroom_low_lidar.pgm`
  - `maps/classroom_low_lidar.yaml`
- Nav2 启动文件改用 `classroom_low_lidar.yaml`。

## 2. 底盘质量与质心

文件：`urdf/spark_base_sim.urdf`

`base_link`：

```xml
<origin xyz="0 0 0.015" rpy="0 0 0"/>
<mass value="1.5"/>
<inertia ixx="0.0074" ixy="0" ixz="0"
         iyy="0.0029" iyz="0"
         izz="0.0087"/>
```

- 质量：0.001 → **1.5 kg**
- 质心高度：0.04 → **0.015 m**

## 3. 轮子与 caster 支撑

文件：`urdf/spark_base_sim.urdf`

- 左右轮 joint damping：最终保持 **0.02**（中途试过 0.10，但转弯时 DWB 报 Failed to make progress，已回退）
- 四个 caster joint 高度：**0.004 → 0.000 m**

```xml
<origin xyz="0.055 0.085 0.000"/>
<origin xyz="0.055 -0.085 0.000"/>
<origin xyz="-0.055 0.085 0.000"/>
<origin xyz="-0.055 -0.085 0.000"/>
```

几何支撑关系：

```text
驱动轮最低点：0.000 m
caster 最低点：0.000 m
底盘最低点：  0.010 m
```

## 4. 接触与驱动参数

文件：`urdf/spark_gazebo.urdf.xacro`

- caster 摩擦：保持 **0.0**（中途试过 0.01，转弯受阻，已回退）
- caster kp：100000 → **50000**
- caster kd：10 → **50**
- 轮子 kd：10 → **50**
- `max_wheel_acceleration`：0.6 → **0.3**

## 5. 顶部诊断 IMU

文件：`urdf/spark_gazebo.urdf.xacro`

传感器位于相机安装座位置，实际父 link 为 `camera_link`，用 pose 偏移到 `camera_bottom_screw_frame`：

```xml
<gazebo reference="camera_link">
  <sensor name="imu_top_sensor" type="imu">
    <pose>-0.0106 -0.0175 -0.0125 0 0 0</pose>
    <frame_name>camera_bottom_screw_frame</frame_name>
  </sensor>
</gazebo>
```

- 物理位置约：x=0.084 m, y=0, z=0.630 m
- 话题：`/imu_top_data`
- 注意：顶部 IMU 的绝对姿态仍存在漂移，暂未用于控制反馈。

## 6. Nav2 控制器参数

文件：`config/nav2_params.yaml`

```yaml
FollowPath:
  acc_lim_x: 0.5
  decel_lim_x: -0.5

velocity_smoother:
  max_accel: [0.5, 0.0, 1.5]
  max_decel: [-0.5, 0.0, -1.5]
```

- `BaseObstacle.scale: 0.05`
- 规划器：`nav2_navfn_planner/NavfnPlanner`
- 地图：`classroom_low_lidar.yaml`

## 7. 测试结论

- 直线阶跃/斜坡：底盘 IMU pitch 约 **0.03°**；顶部 IMU 动态约 **0.7°**，仍存在安装/姿态偏置，未用于控制反馈。
- caster 降到地面后，侧视视频中运动平稳。
- 2026-12-09 完整 4 段导航：全部成功。

```text
goal 0 (2.9, 3.0)    SUCCEEDED  约 42.7 s
goal 1 (0.0, 3.0)    SUCCEEDED  约 14.5 s
goal 2 (2.9, -4.2)   SUCCEEDED  约 44.2 s
goal 3 (0.0, -4.2)   SUCCEEDED  约 13.8 s
```

- 日志中 `Goal failed / Collision Ahead / No valid / Failed to make` 计数为 **0**。
- 最终位姿约 `(0.21, -4.27)`。
- 录屏：顶视 `plan5_top_140.mp4`（本次未启动 RViz 录屏）。
- 测试中发现：轮子 damping 0.10 或 caster 摩擦 0.01 会导致 DWB 转弯时无法推进；最终回退到轮子 damping 0.02、caster 摩擦 0.0，导航恢复正常。
