#!/bin/bash
# =============================================================================
# launch_d435.sh — 以验收要求的分辨率启动 Intel RealSense D435 (ROS 2 Humble)
#
# 验收配置：
#   深度: 1280x720 @ 30fps   (depth_module.depth_profile=1280x720x30)
#   RGB : 1920x1080 @ 30fps  (rgb_camera.color_profile=1920x1080x30)
#
# 注意：realsense2_camera v4.x 的参数名是 *_profile（WxHxFPS 格式），
#       不是旧版的 depth_width/depth_height。RGB 1080p30 + 深度 720p30
#       双流需要 USB3 带宽（约 1.2 Gbps），必须插 USB3 口。
# =============================================================================
set -euo pipefail

NS="${1:-/camera}"   # 命名空间，可用参数覆盖：./launch_d435.sh /camera2

echo "=== [1/2] USB 带宽自检 ==="
SPEED=$(lsusb -t 2>/dev/null | grep -i "8086" -A 0 | grep -oE "5000M|480M" | head -1 || true)
if [[ "$SPEED" == "5000M" ]]; then
    echo "  ✓ 相机连接在 USB3 (SuperSpeed)，带宽满足 1080p30 + 720p30 双流"
elif [[ "$SPEED" == "480M" ]]; then
    echo "  ⚠ 相机连接在 USB2 (480M)，1920x1080@30 + 1280x720@30 无法同时满足，请改插 USB3 口！"
else
    echo "  ? 未检测到连接速度（lsusb -t 无 8086 条目）。确认相机已插好。"
    lsusb | grep -i 8086 || echo "  ✗ 未找到 Intel RealSense 设备"
fi

echo ""
echo "=== [2/2] 启动 realsense2_camera (namespace=$NS) ==="
ros2 run realsense2_camera realsense2_camera_node --ros-args \
    -r __ns:="$NS" \
    -p depth_module.depth_profile:=1280x720x30 \
    -p rgb_camera.color_profile:=1920x1080x30 \
    -p enable_depth:=true \
    -p enable_color:=true \
    -p enable_infra1:=false \
    -p enable_infra2:=false \
    -p enable_gyro:=false \
    -p enable_accel:=false
