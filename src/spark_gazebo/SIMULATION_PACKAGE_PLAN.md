# Spark 仿真功能包分析与拓展计划

日期：2026-12-09  
范围：`spark_gazebo`、`spark_nav_planner` 及其仿真资产

---

## 一、仿真功能包定位

`spark_gazebo` 是 Gazebo Classic 11 + ROS 2 Humble 的 Spark 机器人仿真包，覆盖：

- 机器人模型与传感器仿真
- 多场景 world
- 2D/3D SLAM 数据采集与地图保存
- Nav2 定位、规划、控制、避障
- RViz 可视化与行为树
- 教室导航演示与脚本
- 自定义规划器/平滑器验证

`spark_nav_planner` 是配套的仿真导航算法包：

- `ClearancePlanner`：clearance-aware A* 全局规划器
- `PartialSmoother`：分段路径平滑器

---

## 二、现有仿真资产

### 1. World 场景

当前 `worlds/` 共 12 个文件，核心场景：

| World | 用途 |
|---|---|
| `spark_empty.world` | 空场景，最小验证 |
| `spark_room.world` | 简单房间 |
| `spark_house.world` | TurtleBot3 house 室内场景 |
| `spark_demo.world` | 演示道具 |
| `spark_classroom.world` | 7×10 m 教室：9 套桌椅、讲台、白板、窗户、灯光、顶视/侧视相机 |
| `spark_classroom_nocam.world` | 无相机版本，适合 headless |
| `spark_classroom_roomonly*.world` | 仅房间结构，用于轻量测试 |
| `spark_room_min/lights/pointlights` | 房间光照测试变体 |
| `spark_classroom_fix1.world` | 教室修正版本 |

### 2. 模型资产

```text
models/Desk
models/VisitorChair
models/SquareShelf
```

另有 Gazebo 内置 `ground_plane`、`sun`，以及 house/demo 场景自带模型。

### 3. 机器人模型

文件：

```text
urdf/spark_gazebo.urdf.xacro
urdf/spark_base_sim.urdf
urdf/lidar_sim.urdf
```

结构：

- `base_footprint` / `base_link` / `room_base_link`
- `spark_stack` 上层结构（约 1.22 kg，DAE 网格）
- 左右驱动轮 + 四个 caster
- YDLIDAR G6：`lidar_link` / `laser_frame`
- 底盘 IMU：`IMU_link`
- 顶部诊断 IMU：`camera_bottom_screw_frame` 位置
- RealSense D435：RGB、深度、IR、点云
- 6 个 cliff、8 个 IR bumper frame

### 4. 传感器与 Gazebo 插件

| 话题 | 类型 | 说明 |
|---|---|---|
| `/cmd_vel` | `geometry_msgs/Twist` | 差速驱动输入 |
| `/odom` | `nav_msgs/Odometry` | 里程计 |
| `/joint_states` | `sensor_msgs/JointState` | 左右轮 |
| `/scan` | `sensor_msgs/LaserScan` | YDLIDAR G6 |
| `/imu_data` | `sensor_msgs/Imu` | 底盘 IMU |
| `/imu_top_data` | `sensor_msgs/Imu` | 顶部诊断 IMU |
| `/camera/color/image_raw` | `sensor_msgs/Image` | D435 彩色 |
| `/camera/aligned_depth_to_color/image_raw` | `sensor_msgs/Image` | 对齐深度 |
| `/camera/depth/color/points` | `sensor_msgs/PointCloud2` | 深度点云 |
| `/clock` | `rosgraph_msgs/Clock` | 仿真时间 |

### 5. SLAM 与地图资产

| 资产 | 用途 |
|---|---|
| `classroom_2d.pgm/.yaml` | slam_toolbox 2D 地图（早期 0.70 m 雷达） |
| `classroom_low_lidar.pgm/.yaml` | 低雷达高度重建地图（当前 Nav2 使用） |
| `classroom_cartographer_2d.pgm/.yaml` | Cartographer 2D 栅格 |
| `classroom_cartographer.pbstream` | Cartographer 状态 |
| `classroom_rtabmap_2d.pgm/.yaml` | RTAB-Map 投影 2D 栅格 |
| `classroom_rtabmap.db` | RTAB-Map 3D 数据库 |
| `classroom_rtabmap_cloud.ply` | RTAB-Map 3D 点云 |

### 6. 导航与可视化资产

- `config/nav2_params.yaml`：NavFn/DWB/代价地图/平滑器
- `config/slam_toolbox_2d.yaml`
- `config/rtabmap_3d.yaml`
- `rviz/nav2_classroom.rviz`
- `behavior_trees/navigate_to_pose_smoothed.xml`
- `scripts/nav2_classroom_goal.py`
- `scripts/drive_classroom_loop.py`
- `scripts/save_2d_map.sh`
- `scripts/save_rtabmap.sh`
- `STRUCTURAL_CHANGES.md`
- `snapshots/2026-12-09/`

---

## 三、当前覆盖的功能

### 1. 仿真平台

- 空场景/房间/房子/教室多场景启动
- 可配置 world、起点、朝向、相机、GUI/RViz
- 差速驱动、轮速、里程计
- 激光、IMU、RGB-D、点云
- 接触参数、质量、质心、caster 支撑调整

### 2. SLAM

- slam_toolbox 2D
- Cartographer 2D
- RTAB-Map 2D/3D
- 地图保存与对比
- AMCL 定位

### 3. 导航

- Nav2 map_server/AMCL/planner/controller/BT
- NavFn + DWB 基线
- 自定义 clearance-aware 规划器
- 分段平滑 + SmoothPath
- 教室 4 段导航、避障、返航
- RViz 路径/代价地图/激光/粒子可视化

### 4. 验证与演示

- 直线/阶跃/斜坡测试
- 教室完整导航录屏
- 规划器/控制器参数对比

---

## 四、当前缺口

1. **安装资产不完整**  
   `CMakeLists.txt` 只安装了部分地图：
   - 未安装 `classroom_cartographer.pbstream`
   - 未安装 `classroom_rtabmap_2d.*`
   - 未安装 `classroom_rtabmap.db` / `.ply`  
   从 install 空间运行时这些资产会缺失。

2. **文档过期**  
   `README.md` / `README_SLAM.md` 仍写雷达 0.70 m、两个 caster，与当前结构不一致。

3. **缺少动态场景**  
   没有移动行人、移动障碍、动态门等。

4. **缺少自动化评测**  
   成功率、耗时、路径长度、最小间距、恢复次数仍靠人工统计。

5. **headless 依赖显示**  
   world 中相机导致 Gazebo 需要渲染环境；HDMI 拔出会崩溃。

6. **应用层未接入仿真**  
   YOLO、人脸、跟随、语音、抓取等 app 仍主要面向真机。

7. **机械臂未进入仿真**  
   `spark_carry` 无法完整验证。

---

## 五、可以拓展的仿真应用

### A. 教学实验

- SLAM 算法对比实验
- 全局/局部规划器对比
- 传感器标定与 TF 实验
- Nav2 避障/恢复行为实验
- 视觉检测与目标导航实验

### B. 导航研究

- 动态障碍/行人避让
- 多机器人协同
- 语义地图/拓扑地图
- 主动 SLAM/探索
- 规划器 benchmark
- 控制器对比（DWB/RPP/MPPI）

### C. 感知与具身智能

- YOLO + 深度 + TF 目标定位
- 语义目标导航（“去椅子/桌子”）
- 人脸识别 + 跟随
- VLN/LLM 任务规划

### D. 操作与抓取

- SwiftPro 机械臂/夹爪仿真
- MoveIt2 + ros2_control
- 检测 → 抓取 → 搬运 → 移动抓取

### E. 数字孪生

- 真实地图/点云导入
- 真实传感器参数复现
- sim2real 参数校准

---

## 六、分阶段计划

### Phase 0：仿真包基线整理（1 周）

- [ ] 修正 README/README_SLAM 过期内容
- [ ] 补全 CMake 安装：Cartographer pbstream、RTAB-Map 2D/DB/PLY
- [ ] 统一 world 启动参数与默认场景
- [ ] 增加无相机/headless world 作为默认导航场景
- [ ] 建立 smoke test：Gazebo + `/scan` + `/odom` + `/imu` + Nav2 active
- [ ] 保存当前 4 段导航基线视频和参数快照

**验收：** 连续 3 次启动无需手动干预，4 段导航全部成功。

### Phase 1：场景与评测平台（2 周）

- [ ] 增加动态行人/移动障碍场景
- [ ] 增加多房间/办公室场景
- [ ] 自动记录成功率、耗时、路径长度、最小间距、恢复次数
- [ ] 建立 NavFn/ClearancePlanner/DWB 对比脚本
- [ ] 自动导出顶视/RViz/CSV

**验收：** 3 个场景 × 3 个规划器自动生成对比报告。

### Phase 2：感知仿真化（2–3 周）

- [ ] YOLOv8 接仿真 D435
- [ ] 人脸识别接仿真图像
- [ ] 行人跟随接仿真
- [ ] 语义地图 + 目标导航

**验收：** 教室中完成 3 类目标的检测、定位、导航。

### Phase 3：机械臂与抓取（3–4 周）

- [ ] SwiftPro/夹爪 Gazebo 模型
- [ ] ros2_control + MoveIt2
- [ ] 相机→机械臂标定
- [ ] 检测 → 抓取 → 搬运

**验收：** 完成“找到物体—靠近—抓取—放到指定位置”。

### Phase 4：语音/VLN/多机器人（长期）

- [ ] 仿真音频或文本注入
- [ ] ASR → Nav2 目标
- [ ] VLN/LLM 任务分解
- [ ] 多机器人命名空间与调度

---

## 七、优先级

```text
P0  Phase 0 仿真包基线整理
P1  Phase 1 场景与评测
P2  Phase 2 感知仿真化
P3  Phase 3 机械臂/抓取
P4  Phase 4 语音/VLN/多机器人
```

建议先做 **Phase 0**：补全安装资产、修正文档、固定 headless world、建立 smoke test。  
这是后续所有仿真应用可重复的基础。
