# Spark 功能包分析与后续拓展计划

日期：2026-12-09  
工作区：`~/Music/spark_humble`

---

## 一、当前功能包概览

### 1. 仿真与导航核心

| 包 | 作用 |
|---|---|
| `spark_gazebo` | Gazebo Classic 11 仿真：机器人、传感器、教室/房间/房子场景、SLAM 配置、Nav2 配置、地图、RViz、行为树、测试脚本 |
| `spark_nav_planner` | 自定义 Nav2 全局规划器 `ClearancePlanner` 与局部分段平滑器 `PartialSmoother` |

### 2. 机器人基础包

| 包 | 作用 |
|---|---|
| `spark_description` | Spark 车体、上层结构、雷达、D435、URDF/xacro、网格 |
| `spark_bringup` | 真实机器人驱动启动 |
| `spark_teleop` | 键盘/遥控节点 |
| `spark_common_interfaces` | 视觉、状态、位置等自定义消息/服务 |
| `serial-ros2` | 串口通信（**colcon 包名实际是 `serial`**） |
| `velocity_smoother` | 速度平滑 |

### 3. 应用包

| 包 | 功能 | 当前仿真适配情况 |
|---|---|---|
| `spark_navigation2` | Nav2 bringup、定位、导航、地图 | 已有仿真替代 launch |
| `spark_rtab_map` | RTAB-Map RGB-D/Scan 建图 | 已有 Gazebo 版 RTAB-Map launch |
| `spark_yolov8` | YOLOv8 目标检测、位姿、TF | 可用 D435 图像，需接仿真话题 |
| `spark_face_recognition` | InsightFace 人脸识别 | 可用 D435 图像，需接仿真话题 |
| `spark_follower` | 行人跟随 | 可接仿真，但未集成 |
| `spark_carry` | HSV 目标检测、抓取物体 | 依赖真实机械臂，仿真未接 |
| `spark_voice` | 百度/本地 ASR、TTS、语音导航 | 真实麦克风/音频，仿真未接 |
| `voskros` | Vosk 离线语音识别 | 真实麦克风，仿真未接 |
| `spark_vln` | 视觉语言导航云端推理客户端 | 依赖云服务，仿真未接 |
| `spark_torch` | Torch 推理示例/基础 | 教学示例 |
| `ml_basics` | 机器学习基础课程实践 | 教学 |
| `vision_basics` | 图像读取、相机、ROS2 话题订阅 | 教学 |
| `semi_auto_match_26` | 半自动匹配应用（描述待补充） | 待梳理 |
| `ros2-tensorflow` | TensorFlow/ROS2 示例（**colcon 包名实际是 `ros2_tensorflow`**） | 教学/实验 |
| `spark_slam` | 目录下含 4 个独立 colcon 包：`openslam_gmapping`、`slam_gmapping`、`spark_cartographer`、`spark_slam_transfer` | 已有仿真替代 launch |
| `spark_object_detector` | **空目录**（0 文件），已无实际内容 | 可删 |
| `swiftpro` | SwiftPro 机械臂驱动 + MoveIt 配置 | 仿真未接 |
| `d435_acceptance_test` | D435 三维视觉验收测试 | 已纳入版本库 |

---

## 二、仿真资产清单

### 1. 场景 World

| World | 内容 |
|---|---|
| `spark_empty.world` | 空场景，最小验证 |
| `spark_room.world` | 简单房间 |
| `spark_house.world` | TurtleBot3 house 室内场景 |
| `spark_demo.world` | 演示道具场景 |
| `spark_classroom.world` | 7 × 10 m 教室：**9 套桌椅**（Desk + VisitorChair 各 9）、讲台、白板、窗户、灯光、顶视/侧视相机 |

### 2. 模型资产

```text
models/Desk
models/VisitorChair
models/SquareShelf
```

另有 Gazebo 内置的 `ground_plane`、`sun`，以及 house/demo 场景自带模型。

### 3. 机器人资产

- 底盘：`base_footprint`、`base_link`、`room_base_link`
- 上层结构：`spark_stack`（约 1.22 kg，DAE 网格）
- 驱动：左右轮、四个支撑 caster
- 传感器：
  - YDLIDAR G6：`lidar_link` / `laser_frame`（**当前高度 0.08 m**，早期为 0.70 m）
  - 底盘 IMU：`IMU_link`
  - 顶部诊断 IMU：挂在 `camera_link`，pose `-0.0106 -0.0175 -0.0125`
  - RealSense D435：RGB、深度、点云（`libgazebo_ros_camera.so` 插件；**不产出 IR 话题**）
  - 6 个 cliff sensor（`cliff_front/back_left/right`、`cliff_left/right`）、8 个 IR bumper frame
- 仿真插件：
  - 差速驱动 `/odom`
  - 轮子 `/joint_states`
  - 雷达 `/scan`
  - IMU `/imu_data`、`/imu_top_data`
  - D435 彩色/深度/点云
  - Gazebo `/clock`

### 4. 地图与 SLAM 资产

| 资产 | 说明 |
|---|---|
| `classroom_2d.pgm/.yaml` | slam_toolbox 2D 地图（早期 0.70 m 雷达高度） |
| `classroom_low_lidar.pgm/.yaml` | 低雷达高度重建地图（**当前 Nav2 加载的就是这张**，见 `nav2_classroom.launch.py:16`） |
| `classroom_cartographer_2d.pgm/.yaml` | Cartographer 2D 栅格 |
| `classroom_cartographer.pbstream` | Cartographer 状态（2.4 MB，**已 gitignore**） |
| `classroom_rtabmap_2d.pgm/.yaml` | RTAB-Map 投影 2D 栅格 |
| `classroom_rtabmap.db` | RTAB-Map 3D 数据库（125 MB，**已 gitignore**，超 GitHub 单文件限制） |
| `classroom_rtabmap_cloud.ply` | RTAB-Map 3D 点云（61 MB，**已 gitignore**） |

### 5. 软件资产

- `launch/`：Gazebo、slam_toolbox、Cartographer、RTAB-Map、Nav2
- `config/`：Nav2 参数、slam_toolbox、RTAB-Map
- `rviz/nav2_classroom.rviz`：地图/代价地图/路径/激光/AMCL
- `behavior_trees/navigate_to_pose_smoothed.xml`：带 SmoothPath 的行为树
- `scripts/`：教室巡航、Nav2 目标、地图保存、RTAB-Map 保存
- `STRUCTURAL_CHANGES.md`：结构修改记录
- `snapshots/2026-12-09/`：当前 URDF/参数快照（**注意：内容与当前 `urdf/`、`config/` 完全相同，已无「改动前」对照价值，回滚请用 git 历史**）
- `baseline/plan5/`：4 段导航全成功的基线（日志 + 顶视录屏）
- `baseline/plan4/`：失败基线（goal 0 卡死，用于对比）

---

## 三、当前已覆盖的应用能力

### 1. 仿真与机器人验证

- 差速底盘运动学、里程计、轮速
- 激光、IMU、RGB-D、点云
- 空场景/房间/房子/教室多场景
- 机器人质量、质心、caster 支撑、接触参数调整
- 直线、阶跃、斜坡、转弯稳定性测试

### 2. SLAM 与定位

- slam_toolbox 2D
- Cartographer 2D
- RTAB-Map 2D/3D
- 地图保存、地图对比、AMCL 定位

### 3. 导航

- Nav2 map_server/AMCL/planner/controller/BT
- NavFn 全局规划
- DWB 局部控制
- 自定义 clearance-aware 全局规划器
- 分段平滑器 + SmoothPath 行为树
- RViz 地图/代价地图/路径/粒子/激光可视化
- 教室 4 段导航、避障、返航
- **实测基线（2026-12-09，plan5）**：4 段全部 SUCCEEDED，单目标 14~45s，
  失败计数 0，最终位姿 (0.21, -4.27)。日志与录屏见 `baseline/plan5/`

### 4. 感知/交互/应用（已有代码，仿真集成程度不同）

- YOLOv8 检测与位姿
- InsightFace 人脸识别
- 行人跟随
- HSV 目标抓取（依赖机械臂）
- Vosk/百度语音识别与语音导航
- VLN 云端视觉语言导航客户端
- 机器学习/视觉基础课程实验

---

## 四、当前缺口

1. **机械臂/夹爪未进仿真**：`spark_carry` 无法在 Gazebo 完整验证。
2. **多数应用仍面向真机**：YOLO、人脸、跟随、语音、VLN 没有仿真 launch 封装。
3. **应用之间缺少统一任务编排**：视觉、语音、导航、抓取各自独立。
4. **SLAM/导航评测未自动化**：成功率和指标仍靠人工看日志。
5. **场景资产有限**：缺少动态行人、移动障碍、多房间语义场景。
6. **文档存在过期内容**：~~README 仍写雷达 0.70 m、两个 caster~~ → **已修**（2026-12-09，雷达改 0.08 m、caster 改四个）。
   剩余：`src/spark_gazebo/nav2_params.yaml`（包根目录）无人加载，是历史遗留，建议删除或改名。
7. **启动稳定性**：Nav2 lifecycle/FastDDS 偶发需要手动激活。
   **已确认的一个具体成因**：反复重跑仿真而不关旧实例，会堆出多个同名
   `lifecycle_manager_navigation` / `robot_state_publisher`（`ros2 node list` 出现重复名、
   `/robot_description` 多 publisher），互相打架。重跑前应先清理：
   ```bash
   pkill -f spark_gazebo.launch; pkill -f nav2_classroom.launch
   ros2 daemon stop && ros2 daemon start
   ```
8. **多机器人/调度**：尚无。
9. **`src/spark_gazebo/snapshots/2026-12-09/` 已失效**：内容与当前文件完全相同，不能用于回滚对比。

---

## 五、拓展应用方向

### A. 教学与课程实验

- SLAM 算法对比实验（slam_toolbox / Cartographer / RTAB-Map）
- 全局/局部规划器对比实验
- 传感器标定、坐标系、TF 实验
- 视觉检测、人脸识别、跟随实验
- 语音控制导航实验
- 强化学习/端到端导航实验

### B. 导航与 SLAM 研究

- 动态障碍/行人场景
- 多机器人协同建图与调度
- 语义地图/拓扑地图
- 主动 SLAM/探索
- 规划器 benchmark：成功率、路径长度、最小间距、耗时、恢复次数
- 控制器对比：DWB / RPP / MPPI

### C. 感知与具身智能

- YOLO + 深度 + TF 目标定位
- 语义地图 + 自然语言目标导航
- 人脸识别 + 人员跟随 + 语音交互
- VLN/LLM 任务规划
- 视觉伺服抓取

### D. 操作与抓取

- 加入 SwiftPro 机械臂/夹爪 Gazebo 模型
- MoveIt2 + ros2_control 仿真
- HSV/YOLO 目标检测 → 抓取 → 搬运
- 移动抓取（mobile manipulation）

### E. 数字孪生与真机迁移

- 用真实地图/点云导入 Gazebo
- 真实相机/雷达标定参数复现
- sim2real 参数对比
- 真机与仿真同一套 Nav2/应用 launch

---

## 六、分阶段计划

### Phase 0：平台基线（1 周）

**目标：** 仿真能稳定复现，文档与资产一致。

- [x] 修正 README/README_SLAM 的过期参数（雷达高度、caster）✅ 2026-12-09
- [x] 保存当前教室 4 段导航作为基线视频和日志 ✅ 2026-12-09 → `baseline/plan5/`
- [ ] 将 `STRUCTURAL_CHANGES.md` 作为正式基线（`snapshots/` 已失效，改用 git 历史）
- [ ] 修复 Nav2 lifecycle 启停脚本，做到一条命令启动
- [ ] 增加 headless 启动检查（HDMI/Xvfb）
- [ ] 建立 smoke test：Gazebo + `/scan` + `/odom` + `/imu` + Nav2 active

**验收：** 连续 3 次启动，不手动干预，4 段导航全部成功。

### Phase 1：场景与评测平台（2 周）

**目标：** 从“能跑”变成“可评测”。

- [ ] 增加动态障碍/行人场景
- [ ] 增加多房间/办公室/走廊场景
- [ ] 建立统一场景参数：world、起点、地图、目标
- [ ] 自动记录指标：成功率、耗时、路径长度、最小间距、恢复次数
- [ ] 建立 planner/controller 对比脚本
- [ ] 自动导出顶视/RViz 视频与 CSV

**验收：** 3 个场景 × 3 个规划器，自动生成对比报告。

### Phase 2：感知应用仿真化（2–3 周）

**目标：** 把已有视觉应用接入 Gazebo。

- [ ] YOLOv8 订阅仿真 D435，输出检测与 TF
- [ ] 人脸识别接入仿真图像
- [ ] 行人跟随接入仿真
- [ ] 语义地图：目标类别 + 地图位置
- [ ] 视觉目标导航：说“去椅子/桌子”并导航

**验收：** 在教室内完成至少 3 类目标的检测、定位和导航。

### Phase 3：机械臂与抓取（3–4 周）

**目标：** 补上 `spark_carry` 的仿真能力。

- [ ] 引入 SwiftPro/夹爪 URDF 与 Gazebo 模型
- [ ] 配置 ros2_control 和 MoveIt2
- [ ] 标定相机→机械臂坐标
- [ ] HSV/YOLO 检测 → 抓取 → 搬运
- [ ] 移动抓取任务

**验收：** 教室内完成“找到物体—靠近—抓取—放到指定位置”。

### Phase 4：语音与 VLN（2–3 周）

**目标：** 自然语言/语音驱动导航。

- [ ] 仿真音频输入或文本注入
- [ ] Vosk/ASR → 意图解析 → Nav2 目标
- [ ] TTS 反馈
- [ ] VLN 云端/本地模型接入
- [ ] LLM 任务分解：多步导航/抓取

**验收：** 语音说“去讲台/去某张桌子”，机器人完成导航并反馈。

### Phase 5：多机器人与数字孪生（长期）

- [ ] 多机器人命名空间、地图共享、冲突避让
- [ ] 真实地图/点云导入
- [ ] sim2real 参数校准
- [ ] 教学实验平台化

---

## 七、优先级建议

```text
P0：Phase 0 平台基线
P1：Phase 1 场景与评测
P2：Phase 2 视觉感知仿真化
P3：Phase 3 机械臂/抓取
P4：Phase 4 语音/VLN
P5：Phase 5 多机器人/数字孪生
```

建议先做 **Phase 0 + Phase 1**，因为它们决定后续所有应用是否可重复、可比较。
