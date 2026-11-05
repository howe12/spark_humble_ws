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
import threading
import numpy as np
import cv2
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
def extract_center_depth(depth_img_m, size=80, fix_center=False):
    """取深度图中心区域的深度中值作为观测

    用中值而非均值: 抗边缘/反光离群点 (与 depth_roi_demo 的 median 思想一致)
    fix_center=True  : 固定中心块采样 (演示滤波用, 绿框不乱跳)
    fix_center=False : 中心无效时自动向外扫描, 取有效点最多的块
    返回 (depth, (y0,y1,x0,x1)) — 第二项是采样块坐标, 用于可视化
    整帧无效返回 (None, None)
    """
    h, w = depth_img_m.shape

    def block_stat(y0, y1, x0, x1):
        c = depth_img_m[y0:y1, x0:x1]
        valid = c[(c > 0.05) & (c < 3.0)]     # 滤0 + 滤超量程
        return len(valid), valid

    # 中心 (80×80)
    box = (h//2 - size//2, h//2 + size//2, w//2 - size//2, w//2 + size//2)
    n, valid = block_stat(*box)

    # fix_center=True 时不做扫描, 直接返回中心 (即使有效点少)
    if fix_center:
        if n < size * size * 0.15:            # 中心几乎全无效才放弃
            return None, None
        return float(np.median(valid)), box

    # fix_center=False: 中心无效 → 逐块扫描, 找有效点最多的 80×80 块
    if n < size * size * 0.3:
        best_n, best_valid, best_box = 0, None, None
        for y0 in range(0, h - size, size // 2):
            for x0 in range(0, w - size, size // 2):
                b2 = (y0, y0 + size, x0, x0 + size)
                n2, v2 = block_stat(*b2)
                if n2 > best_n:
                    best_n, best_valid, best_box = n2, v2, b2
        n, valid, box = best_n, best_valid, best_box
        if best_valid is None:
            return None, None

    if n < size * size * 0.15:                # 整帧有效点太少
        return None, None
    return float(np.median(valid)), box


# ============ ROS2 节点 ============
class TemporalFilterNode(Node):
    def __init__(self, fix_center=False):
        super().__init__('depth_temporal_filter')
        self.bridge = CvBridge()
        self.depth = None
        self.fix_center = fix_center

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

        # 可视化: 独立线程显示, 避免 imshow/waitKey 阻塞 ROS 回调
        self._vis_frame = None       # 待显示帧 (主线程画, 显示线程取)
        self._vis_lock = threading.Lock()
        self._vis_thread = threading.Thread(target=self._vis_loop, daemon=True)
        self._vis_thread.start()

        self.get_logger().info('时序滤波演示启动 — 请让目标在相机前移动')
        # 每 0.5s 检查一次是否有数据, 无数据时提示 (便于排查)
        self.create_timer(0.5, self.process)
        self._no_data_ticks = 0
        self.create_timer(2.0, self._check_alive)

    def _check_alive(self):
        """每 2s 检查: 若从未收到数据, 打印提示 (区分相机问题 vs 程序问题)"""
        if not hasattr(self, '_depth_msg') and self.depth is None:
            self._no_data_ticks += 1
            if self._no_data_ticks == 1:
                self.get_logger().warn(
                    '未收到深度数据! 请确认相机在运行: '
                    'ros2 launch camera_driver_transfer d435.launch.py')
            elif self._no_data_ticks > 10:
                self.get_logger().error(
                    '持续无数据 — 检查话题: ros2 topic echo '
                    '/camera/aligned_depth_to_color/image_raw')
        else:
            self._no_data_ticks = 0

    def cb_depth(self, msg):
        # 只缓存原始 msg, 不做转换 (转换挪到 process 里, 0.5s一次)
        self._depth_msg = msg

    def process(self):
        # 优先用缓存的 msg 转换; 若已直接赋值 depth 则直接用
        if not hasattr(self, '_depth_msg') and self.depth is None:
            return
        if hasattr(self, '_depth_msg'):
            try:
                self.depth = self.bridge.imgmsg_to_cv2(
                    self._depth_msg, '32FC1') / 1000.0
            except Exception as e:
                print(f'[转换异常] {e}')
                return
        self.frames += 1

        # 1. 提取观测 (中心区域中值, 真实噪声) + 采样块坐标
        obs, box = extract_center_depth(self.depth, fix_center=self.fix_center)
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

        # 4. 可视化: 深度热力图 + 采样区域绿框 + 三通道数值
        self.render(self.depth, box, raw, ema, kal)

        # 5. 每 2 帧打印一行
        if self.frames % 2 == 0:
            t = time.time() - self.start_t
            print(f'[t={t:5.1f}s] raw={raw:.3f}m  ema={ema:.3f}m  '
                  f'kalman={kal:.3f}m')

        # 6. 每 20 帧打印波动统计 (标准差越小越稳)
        if self.frames % 20 == 0:
            n = 20
            r = np.array(self.raw_hist[-n:])
            e = np.array(self.ema_hist[-n:])
            k = np.array(self.kal_hist[-n:])
            print(f'  └─ 近{n}帧标准差: raw={r.std():.3f}  '
                  f'ema={e.std():.3f}  kalman={k.std():.3f}  '
                  f'(越小越稳)')

    def render(self, depth_m, box, raw, ema, kal):
        """渲染一帧 (轻量, 只画图不显示) — 显示交给 _vis_loop 线程"""
        # 深度(米) → 0~255 热力图 (clip 到 0~3m, 与 depth_roi_demo 一致)
        d = np.clip(depth_m, 0, 3.0) / 3.0 * 255.0
        vis = cv2.applyColorMap(d.astype(np.uint8), cv2.COLORMAP_JET)

        # 画采样区域绿框 + 中心十字
        y0, y1, x0, x1 = box
        cv2.rectangle(vis, (x0, y0), (x1, y1), (0, 255, 0), 2)
        ccx, ccy = (x0 + x1) // 2, (y0 + y1) // 2
        cv2.circle(vis, (ccx, ccy), 4, (255, 255, 255), -1)
        cv2.line(vis, (ccx - 12, ccy), (ccx + 12, ccy), (255, 255, 255), 1)
        cv2.line(vis, (ccx, ccy - 12), (ccx, ccy + 12), (255, 255, 255), 1)

        # 顶部叠加三通道数值
        txt = f'raw={raw:.2f}m  ema={ema:.2f}m  kalman={kal:.2f}m'
        cv2.putText(vis, txt, (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 255, 255), 2)

        # 缓存帧, 显示线程取走 (加锁避免竞态)
        with self._vis_lock:
            self._vis_frame = vis

    def _vis_loop(self):
        """独立显示线程: 只做 imshow + waitKey, 不阻塞 ROS 回调"""
        # 无图形环境时直接退出显示线程 (程序仍正常输出数值)
        if not os.environ.get('DISPLAY'):
            return
        try:
            cv2.namedWindow('depth_temporal_filter', cv2.WINDOW_NORMAL)
            while True:
                with self._vis_lock:
                    frame = self._vis_frame
                    self._vis_frame = None
                if frame is not None:
                    cv2.imshow('depth_temporal_filter', frame)
                cv2.waitKey(50)          # 20fps 显示节奏, 卡顿不会拖累回调
        except Exception as e:
            print(f'[可视化线程退出] {e} — 无窗口但数值照常输出')


def main():
    # --fix-center: 固定中心采样(演示滤波), 默认自动跳块
    fix_center = '--fix-center' in sys.argv

    rclpy.init()
    node = TemporalFilterNode(fix_center=fix_center)
    if fix_center:
        node.get_logger().info('固定中心采样模式 — 绿框固定在画面中心, 便于观察滤波')
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
