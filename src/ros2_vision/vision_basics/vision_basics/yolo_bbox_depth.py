#!/usr/bin/env python3
"""03-2 §3.2 目标检测与深度融合: YOLO bbox + 深度融合教学演示

流程:
  RGB 帧 → YOLOv8 检测 person → 得到 bbox
  bbox 区域 → 从对齐深度图提取深度 → 滤0 → 统计 (mean/median/min)
  对比: bbox 采样 vs 3D ROI 点云质心 (两种融合路线的深度差异)

运行:
  终端1: ros2 launch camera_driver_transfer d435.launch.py
  终端2: python3.10 yolo_bbox_depth.py

依赖: ultralytics (yolov8n.pt 已在 model/ 目录)
"""

import sys
import os
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
from ultralytics import YOLO

# 模型路径: 优先 install/share, 回退源码目录
PKG = 'vision_basics'


def find_model(name='yolov8n.pt'):
    cands = [
        os.path.expanduser(
            f'~/Music/spark_humble/src/ros2_vision/vision_basics/model/{name}'),
        os.path.expanduser(
            f'~/Music/spark_humble/install/vision_basics/share/vision_basics/model/{name}'),
    ]
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(f'找不到模型 {name}, 请先下载到 model/ 目录')


# 与 depth_roi_demo.py 相同的 ROI 参数 (3D 空间, 米)
ROI_X_MIN, ROI_X_MAX = -0.2, 0.2
ROI_Y_MIN, ROI_Y_MAX = -0.5, 0.5
ROI_Z_MIN, ROI_Z_MAX = 0.1, 1.5


class YoloBboxDepth(Node):
    def __init__(self):
        super().__init__('yolo_bbox_depth')
        self.bridge = CvBridge()
        self.rgb = None
        self.depth = None   # 米, 32FC1
        self.cx_c, self.cy_c, self.fx_c, self.fy_c = 0, 0, 0, 0

        # 彩色内参话题
        self.create_subscription(
            Image, '/camera/color/image_raw', self.cb_rgb, 10)
        self.create_subscription(
            Image, '/camera/aligned_depth_to_color/image_raw',
            self.cb_depth, 10)

        # 加载 YOLO
        self.model = YOLO(find_model('yolov8n.pt'))
        self.get_logger().info('YOLOv8n 加载完成')

        self.create_timer(1.0, self.process)

    def cb_rgb(self, msg):
        self.rgb = self.bridge.imgmsg_to_cv2(msg, 'bgr8')
        # 从消息头取内参(如果 camera_info 订阅, 这里先用默认)
        if self.fx_c == 0:
            self.fx_c, self.fy_c = 605.0, 604.0   # 实测值
            self.cx_c, self.cy_c = 320.0, 236.0

    def cb_depth(self, msg):
        # 16UC1 毫米 → 米 (关键: 不 /1000 会全错)
        self.depth = self.bridge.imgmsg_to_cv2(msg, '32FC1') / 1000.0

    def depth_from_bbox(self, x1, y1, x2, y2):
        """bbox 内深度统计: 裁剪 → 滤0 → mean/median/min"""
        z = self.depth[int(y1):int(y2), int(x1):int(x2)].astype(np.float32)
        valid = (z > 0.05) & (z < 3.0)
        zz = z[valid]
        if len(zz) < 50:
            return None
        return dict(
            n=len(zz),
            mean=float(zz.mean()),
            median=float(np.median(zz)),
            min=float(zz.min()),
        )

    def depth_from_roi(self):
        """3D ROI 点云质心 (对照 depth_roi_demo.py 的思路)"""
        d = self.depth
        h, w = d.shape
        # 反投影到相机系 (彩色内参, 与 RGB 对齐)
        u = np.arange(w)
        v = np.arange(h)
        U, V = np.meshgrid(u, v)
        Z = d
        X = (U - self.cx_c) * Z / self.fx_c
        Y = (V - self.cy_c) * Z / self.fy_c

        valid = ((Z > 0.05) & (Z < 3.0) &
                 (X > ROI_X_MIN) & (X < ROI_X_MAX) &
                 (Y > ROI_Y_MIN) & (Y < ROI_Y_MAX) &
                 (Z > ROI_Z_MIN) & (Z < ROI_Z_MAX))
        zz = Z[valid]
        xx = X[valid]
        if len(zz) < 200:
            return None
        return dict(
            n=len(zz),
            cx=float(xx.mean()),
            mean=float(zz.mean()),
            median=float(np.median(zz)),
            min=float(zz.min()),
        )

    def process(self):
        if self.rgb is None or self.depth is None:
            self.get_logger().warn('等待相机数据...', throttle_duration_sec=3.0)
            return

        # YOLO 检测
        results = self.model(self.rgb, verbose=False, conf=0.45)
        r = results[0]

        # 绘制
        img = self.rgb.copy()
        stats = []

        # 只处理 person (class 0)
        persons = [(b.xyxy[0].tolist(), float(b.conf))
                   for b in r.boxes if int(b.cls) == 0] if r.boxes is not None else []

        if not persons:
            cv2.putText(img, 'no person', (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            self.show(img)
            return

        for (x1, y1, x2, y2), conf in persons:
            bd = self.depth_from_bbox(x1, y1, x2, y2)
            # 画 bbox
            cv2.rectangle(img, (int(x1), int(y1)), (int(x2), int(y2)),
                          (0, 255, 0), 2)
            label = f'person {conf:.2f}'
            if bd:
                label += f' bbox:{bd["median"]:.2f}m'
                # bbox 中心点
                ccx, ccy = int((x1 + x2) / 2), int((y1 + y2) / 2)
                cv2.circle(img, (ccx, ccy), 5, (0, 0, 255), -1)
                stats.append(('bbox', bd))
            cv2.putText(img, label, (int(x1), int(y1) - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)

        # 3D ROI 质心 (整帧)
        rd = self.depth_from_roi()
        if rd:
            stats.append(('roi3d', rd))
            # 质心投影到像素
            pxc = int(rd['cx'] * self.fx_c / rd['median'] + self.cx_c)
            pyc = int(0 * self.fy_c / rd['median'] + self.cy_c)
            cv2.circle(img, (pxc, pyc), 8, (255, 0, 0), -1)
            cv2.putText(img, f'roi3d:{rd["median"]:.2f}m n={rd["n"]}',
                        (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)

        # 输出对比
        if len(stats) == 2:
            b, r3 = stats[0][1], stats[1][1]
            print(f'[对比] bbox median={b["median"]:.3f}m n={b["n"]} | '
                  f'roi3d median={r3["median"]:.3f}m n={r3["n"]} | '
                  f'差={abs(b["median"]-r3["median"])*100:.1f}cm')

        self.show(img)

    def show(self, img):
        cv2.namedWindow('yolo_bbox_depth', cv2.WINDOW_NORMAL)
        cv2.imshow('yolo_bbox_depth', img)
        cv2.waitKey(1)


def main():
    rclpy.init()
    node = YoloBboxDepth()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
