# 教师参考答案：从基线到当前版本

## 基线问题

学生版基线：

```text
lidar z = 0.70 m
map = classroom_2d
base_link mass = 0.001 kg
caster z = 0.004 m（离地 4 mm）
inflation = 0.22
cost_scaling = 3.0
BaseObstacle.scale = 0.02
acc_lim_x = 2.5
```

典型现象：

- 转弯/返回段贴桌角；
- 低矮桌腿/椅腿不在 0.70 m 雷达和地图里；
- caster 不承载，只有两个轮子支撑，加减速前后点头；
- DWB 障碍物权重低，路径跟踪权重高，切内弯。

## 参考修改

### 1. 传感器与地图

```text
lidar_link_joint z: 0.70 → 0.08
laser_frame z ≈ 0.122
重建 classroom_low_lidar
```

地图尺寸约 `142 × 202 @ 0.05 m`，origin `[-3.56, -5.05, 0]`。

### 2. 底盘质量与支撑

```text
base_link mass: 0.001 → 1.5 kg
质心 z: 0 → 0.015 m
caster z: 0.004 → 0.000 m
```

四个 caster 与驱动轮同时接触地面。

### 3. 接触与驱动

```text
caster kp: 100000 → 50000
caster kd: 10 → 50
wheel kd: 10 → 50
max_wheel_acceleration: 0.6 → 0.3
```

注意：

```text
wheel damping 0.10 会导致 DWB 转弯时报 Failed to make progress
caster 摩擦 0.01 也会导致转弯受阻
最终保持 wheel damping 0.02、caster friction 0.0
```

### 4. Nav2 参数

```text
inflation_radius: 0.22 → 0.30
cost_scaling_factor: 3.0 → 1.8
BaseObstacle.scale: 0.02 → 0.05
acc_lim_x: 2.5 → 0.5
decel_lim_x: -2.5 → -0.5
velocity_smoother max_accel/max_decel: 2.5 → 0.5/1.5
```

### 5. 规划与平滑

- 规划器仍使用 NavFn；
- 教师版包含 `SmoothPath + PartialSmoother` 行为树；
- 平滑器有时因碰撞检查回退原始路径，这不是导航失败；
- 低高度地图下 `BaseObstacle.scale=0.05` 是能完成 4 段的折中值。

## 教师版验证结果

当前结构下完整 4 段：

```text
goal 0 (2.9, 3.0)    SUCCEEDED   约 42.7 s
goal 1 (0.0, 3.0)    SUCCEEDED   约 14.5 s
goal 2 (2.9, -4.2)   SUCCEEDED   约 44.2 s
goal 3 (0.0, -4.2)   SUCCEEDED   约 13.8 s
```

```text
Goal failed：0
Collision Ahead：0
No valid trajectories：0
Failed to make progress：0
```

## 教学提示

- 不要直接把教师参数发给学生；
- 让学生先解释“为什么 caster 离地会导致前后点头”；
- 让学生比较“0.70 m 雷达 + 高地图”和“低雷达 + 低地图”的 costmap 差异；
- 让学生观察 `BaseObstacle.scale` 过大/过小的副作用；
- 鼓励用中心线航点、footprint_padding、不同 planner 等替代方案。
