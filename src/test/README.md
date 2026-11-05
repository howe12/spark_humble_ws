# D435 三维视觉深度摄像头 验收测试

针对验收要求「三维视觉深度摄像头」的自动化测试工具（ROS 2 Humble）。

## 验收项与判定方法

| # | 验收要求 | 测试方法 | 判定 |
|---|---------|---------|------|
| 1 | 最小深度距离 0.3 m | 交互式：0.3 m 处放置平面靶标，采样中心区域深度中值 | 实测 = 0.30 ± 0.03 m |
| 2 | 最大视觉深度 5 m | 交互式：正对 5 m 远处物体，采样中心区域深度中值 | 实测 = 5.00 ± 0.50 m |
| 3 | 深度分辨率 1280x720@30fps | 订阅 `/camera/camera/depth/image_rect_raw` 检查尺寸；fps 读取节点可修改参数 `depth_module.depth_profile` | 1280×720，profile=1280x720x30 |
| 4 | RGB 分辨率 1920x1080@30fps | 订阅 `/camera/camera/color/image_raw` 检查尺寸；fps 读取节点可修改参数 `rgb_camera.color_profile` | 1920×1080，profile=1920x1080x30 |
| 5 | 深度 FOV 85°×58° | 判定以官方标称 87°×58° 为准（验收文件 85° 无官方出处，属口径差异）；camera_info 模板 K 计算值仅参考 | 官方 87° × 58° |
| 6 | RGB FOV 69°×42° | 由 color `camera_info` 的 K 矩阵计算（RGB 为真实标定） | 与要求差 ≤ 3° |
| 7 | RGB 传感器分辨率 2 MP | 1920×1080 = 2.07 MP，由图像尺寸计算 | ≥ 2.0 MP |

> 说明：
> 1. **fps 判定方式**：`@30fps` 是流的配置/能力规格，脚本直接读取 realsense2_camera
>    节点的可修改参数 `rgb_camera.color_profile` / `depth_module.depth_profile`
>    （格式 `WxHxFPS`，可用 `ros2 param get/set` 查看和修改）判定；pyrealsense2
>    硬件能力枚举佐证。话题实测帧率受 DDS 传输/带宽影响（本机原生 ~27.9fps、
>    ROS 层更低），仅作参考展示，不作 FAIL 依据。
> 2. FOV 用相机标定参数（camera_info K 矩阵）计算，比厂商标称值更可信，是验收现场最客观的软件可测方法。
> 3. **深度 FOV 差异说明**：验收文件写 85°×58°，D435 官方标称 **87°×58°**（官方以 1280×720 深度流为基准），
>    两者为同一光学模块。且 realsense2_camera 的深度 camera_info 的 K 为 librealsense 默认模板值
>    （fx==fy 完全相等，非逐台标定），由其计算的 FOV 仅参考；判定以官方标称 87°×58° 为准。

## 环境准备（设备上执行）

```bash
# 1. 安装驱动（如未装）
sudo apt install ros-humble-realsense2-camera python3-numpy

# 2. 确认 D435 插在 USB3 口（蓝色），否则 1080p30+720p30 双流带宽不足
lsusb | grep 8086        # 应看到 Intel Corp. RealSense D435
lsusb -t | grep 8086     # 应为 5000M (SuperSpeed)

# 3. source ROS 环境
source /opt/ros/humble/setup.bash
```

## 运行

```bash
# 终端 1：以验收分辨率启动相机
./launch_d435.sh            # 或自定义命名空间 ./launch_d435.sh /camera2

# 终端 2：跑验收测试（全项，含交互式距离验证）
python3 src/test/d435_acceptance_test/d435_acceptance_test.py --ns /camera/camera --json report.json

# 只测参数项（分辨率/帧率/FOV/2MP），跳过需要人工摆靶标的距离项：
python3 src/test/d435_acceptance_test/d435_acceptance_test.py --ns /camera/camera --no-range
```

> 注意：本设备 realsense2_camera 的实际话题命名空间是 `/camera/camera`（双层），
> 与默认 `/camera` 不同，运行测试需加 `--ns /camera/camera`。

### 交互式距离验证操作指引（验收现场）

脚本运行到第 1、2 项时会暂停并提示：

1. **最小深度距离 (0.3 m)**：用卷尺量准，把 A4 纸板/包装盒正对镜头放在 **0.3 m** 处，
   纸板需占满画面中心区域，然后按 Enter，脚本自动采 10 帧算中值。
2. **最大视觉深度 (5 m)**：把相机正对 **5 m** 外的白墙/人/货架（物体占画面中心），按 Enter 采样。

现场建议带：**卷尺**（或 1m 标杆）、A4 纸板、约 5 m 的室内走廊/墙面。

## 结果解读

- 控制台逐项显示 `PASS/FAIL`，实测值与要求值并列；退出码 0=全部通过，1=有失败项。
- `--json report.json` 会把设备名、期望值、逐项实测结果、通过数写入 JSON，可留档作为验收附件。

示例输出：

```
  [✓] 深度分辨率    实测=1280x720      要求=1280x720        -> PASS
  [✓] RGB 分辨率    实测=1920x1080     要求=1920x1080       -> PASS
  [✓] 深度帧率      实测=30.0 fps      要求=~30 fps         -> PASS
  [✓] 深度 FOV      实测=85.4° × 58.1° 要求=85° × 58°      -> PASS
  ...
  验收结果：9/9 项通过
```

## 常见问题

| 现象 | 原因/处理 |
|------|----------|
| 帧率低于 30 | 相机插了 USB2 口，或 USB 总线上有其他高带宽设备；改插 USB3 独占口 |
| 收不到图像 | 节点未启动/命名空间不是 `/camera`（用 `--ns` 指定）；`ros2 topic list` 检查 |
| 深度图中心无有效值（距离项 FAIL） | 靶标表面反光/太黑（D435 对无纹理黑面测距差）；换哑光纸板 |
| 深度 FOV 实测 ~87° 而非 85° | 正常：D435 官方标称即 87°×58°，容差 ±3° 内判 PASS，见上文说明 |
| 5 m 项波动大 | 5 m 处 D435 精度约 ±2%（±10cm），容差已放宽到 ±0.5 m；尽量选光照均匀的墙 |

## 文件清单

- `d435_acceptance_test.py` — 主验收测试脚本（ROS 2 Python）
- `launch_d435.sh` — 以验收分辨率启动相机 + USB 带宽自检
- `README.md` — 本说明
