#!/usr/bin/env python3
"""03-2 §4.2 深度滤波与时序平滑: 真机演示 EMA vs 卡尔曼

参考版 §4.2 有 DepthFilter(EMA) 和 KalmanDepthFilter 两个类,
但只用 np.random 模拟数据演示。本程序把它落到真机:
  1. 订阅对齐深度图, 提取中心区域深度作为观测序列 (真实噪声!)
  2. 同一串观测分别跑 原始 / EMA(α=0.3) / 卡尔曼
  3. 对比平滑前后: 每帧数值 + 波动幅度(标准差)

运行:
  终端1: ros2 launch camera_driver_transfer d435.launch.py
  终端2: python3.10 depth_temporal_filter.py

坐标系/单位: 对齐深度图 16UC1 毫米 → /1000 转米
"""

import sys
import os
import time
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge


# ============ 参考版 DepthFilter (EMA) 移植, 加中文注释 ============
class DepthFilter:
    """指数移动平均 (EMA): depth_new = α·obs + (1-α)·depth_old

    α 越小平滑越强(响应慢), α 越大响应快(噪声抑制弱)
    """

    def __init__(self, alpha=0.3, initial_value=None):
        self.alpha = alpha
        self.depth = initial_value
        self.history = []

    def update(self, new_depth):
        """输入新观测, 返回平滑后深度。None/<=0 视为无效, 保留旧值"""
        if new_depth is None or new_depth <= 0:
            self.history.append(self.depth)
            return self.depth
        if self.depth is None:
            self.depth = new_depth
        else:
            self.depth = self.alpha * new_depth + (1 - self.alpha) * self.depth
        self.history.append(self.depth)
        return self.depth


# ============ 参考版 KalmanDepthFilter 移植, 加中文注释 ============
class KalmanDepthFilter:
    """一维卡尔曼: 状态=[深度, 深度变化率], 同时估计距离和速度

    Q=过程噪声(目标移动不确定性), R=测量噪声(传感器不确定性)
    """

    def __init__(self, process_noise=0.05, measurement_noise=0.3):
        self.x = None        # 深度
        self.v = None        # 深度变化率
        self.P = None        # 状态协方差
        self.Q = process_noise ** 2
        self.R = measurement_noise ** 2

    def predict(self, dt=1.0):
        """预测: x += v·dt (假设匀速)"""
        if self.x is None:
            return
        F = np.array([[1, dt], [0, 1]])
        x_pred = F @ np.array([self.x, self.v])
        self.P = F @ self.P @ F.T + self.Q * np.eye(2)
        self.x, self.v = x_pred

    def update(self, measurement):
        """更新: 融合新测量, 标准卡尔曼增益公式 K = P·Hᵀ/S"""
        if measurement is None or measurement <= 0:
            return
        if self.x is None:
            self.x = measurement
            self.v = 0.0
            self.P = np.eye(2) * self.R
            return
        H = np.array([[1, 0]])
        S = float(H @ self.P @ H.T + self.R)       # 残差协方差(标量)
        K = (self.P @ H.T).reshape(-1) / S         # 卡尔曼增益(2,) — 必须展平!
        y = float(measurement - H @ np.array([self.x, self.v]))  # 残差(标量)
        state = np.array([self.x, self.v]) + K * y
        self.x, self.v = state
        self.P = (np.eye(2) - np.outer(K, H)) @ self.P

    def get_depth(self):
        return self.x


# ============ 观测值提取: 中心区域深度中值 ============
def extract_center_depth(depth_img_m, size=80):
    """取深度图中心区域的深度中值作为观测

    用中值而非均值: 抗边缘/反光离群点 (与 depth_roi_demo 的 median 思想一致)
    中心区域若无效(全是0), 自动向外扩大到全图, 取有效点最多的块
    返回 None 表示整帧都无效
    """
    h, w = depth_img_m.shape

    def block_stat(y0, y1, x0, x1):
        c = depth_img_m[y0:y1, x0:x1]
        valid = c[(c > 0.05) & (c < 3.0)]     # 滤0 + 滤超量程
        return len(valid), valid

    # 先试中心 (80×80)
    n, valid = block_stat(h//2 - size//2, h//2 + size//2,
                          w//2 - size//2, w//2 + size//2)
    if n < size * size * 0.3:
        # 中心无效 → 逐块扫描, 找有效点最多的 80×80 块
        best_n, best_valid = 0, None
        for y0 in range(0, h - size, size // 2):
            for x0 in range(0, w - size, size // 2):
                n2, v2 = block_stat(y0, y0 + size, x0, x0 + size)
                if n2 > best_n:
                    best_n, best_valid = n2, v2
        n, valid = best_n, best_valid
        if best_valid is None:
            return None

    if n < size * size * 0.15:                # 整帧有效点太少
        return None
    return float(np.median(valid))


# ============ ROS2 节点 ============
class TemporalFilterNode(Node):
    def __init__(self):
        super().__init__('depth_temporal_filter')
        self.bridge = CvBridge()
        self.depth = None

        self.create_subscription(
            Image, '/camera/aligned_depth_to_color/image_raw',
            self.cb_depth, 10)

        # 三个滤波器: 原始(不滤波) / EMA / 卡尔曼
        self.ema = DepthFilter(alpha=0.3)
        self.kalman = KalmanDepthFilter(process_noise=0.05,
                                        measurement_noise=0.3)

        # 统计用缓冲
        self.raw_hist, self.ema_hist, self.kal_hist = [], [], []
        self.frames = 0
        self.start_t = time.time()

        self.get_logger().info('时序滤波演示启动 — 请让目标在相机前移动')
        self.create_timer(0.5, self.process)

    def cb_depth(self, msg):
        # 16UC1 毫米 → 米 (关键: 不 /1000 深度全错)
        self.depth = self.bridge.imgmsg_to_cv2(msg, '32FC1') / 1000.0

    def process(self):
        if self.depth is None:
            return
        self.frames += 1

        # 1. 提取观测 (中心区域中值, 真实噪声)
        obs = extract_center_depth(self.depth)
        if obs is None:
            return

        # 2. 三个通道
        raw = obs                                   # 原始
        ema = self.ema.update(obs)                  # EMA
        self.kalman.predict(dt=0.5)                 # 卡尔曼预测 (0.5s定时)
        self.kalman.update(obs)
        kal = self.kalman.get_depth()

        # 3. 记录 + 统计
        self.raw_hist.append(raw)
        self.ema_hist.append(ema)
        self.kal_hist.append(kal)

        # 4. 每 2 帧打印一行
        if self.frames % 2 == 0:
            t = time.time() - self.start_t
            print(f'[t={t:5.1f}s] raw={raw:.3f}m  ema={ema:.3f}m  '
                  f'kalman={kal:.3f}m')

        # 5. 每 20 帧打印波动统计 (标准差越小越稳)
        if self.frames % 20 == 0:
            n = 20
            r = np.array(self.raw_hist[-n:])
            e = np.array(self.ema_hist[-n:])
            k = np.array(self.kal_hist[-n:])
            print(f'  └─ 近{n}帧标准差: raw={r.std():.3f}  '
                  f'ema={e.std():.3f}  kalman={k.std():.3f}  '
                  f'(越小越稳)')


def main():
    rclpy.init()
    node = TemporalFilterNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        rclpy.shutdown()


if __name__ == '__main__':
    main()
