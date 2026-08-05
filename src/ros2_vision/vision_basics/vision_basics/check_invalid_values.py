#!/usr/bin/env python3
"""实测验证: 深度图与点云中的无效值 (0值/NaN) 分布"""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo, PointCloud2
import sensor_msgs_py.point_cloud2 as pc2
from cv_bridge import CvBridge
import numpy as np
import threading


class InvalidCheck(Node):
    def __init__(self):
        super().__init__('invalid_check')
        self.bridge = CvBridge()
        self.depth = None   # aligned 深度图 (原始值, 未转米)
        self.cloud = None   # 点云 (N,3)
        self.done = False

        self.create_subscription(
            Image, '/camera/aligned_depth_to_color/image_raw',
            self.cb_depth, 10)
        self.create_subscription(
            PointCloud2, '/camera/depth/color/points',
            self.cb_cloud, 10)
        self.create_timer(2.0, self.check)

    def cb_depth(self, msg):
        self.depth = self.bridge.imgmsg_to_cv2(msg, '16UC1')

    def cb_cloud(self, msg):
        self.cloud = pc2.read_points_numpy(
            msg, field_names=('x', 'y', 'z'), skip_nans=True)

    def check(self):
        if self.depth is None or self.cloud is None or self.done:
            return
        self.done = True

        d = self.depth.astype(np.float32)
        print("=" * 60)
        print("【深度图 /camera/aligned_depth_to_color/image_raw (16UC1, 毫米)】")
        print(f"  尺寸: {d.shape}, 总像素: {d.size}")
        print(f"  值为 0 的像素: {(d == 0).sum()} ({(d == 0).sum()/d.size*100:.1f}%)")
        print(f"  极小值(<10mm): {(d > 0).__and__(d < 10).sum()}")
        print(f"  值域: {d.min()} ~ {d.max()} mm")
        print(f"  非零像素: {(d > 0).sum()} ({100*(d>0).sum()/d.size:.1f}%)")

        print()
        print("【点云 /camera/depth/color/points (米)】")
        c = self.cloud
        print(f"  总点数: {len(c)}")
        print(f"  z==0 的点: {(c[:, 2] == 0).sum()} ({(c[:, 2] == 0).sum()/len(c)*100:.2f}%)")
        print(f"  z<=0.05 的点: {(c[:, 2] <= 0.05).sum()} ({(c[:, 2] <= 0.05).sum()/len(c)*100:.2f}%)")
        print(f"  NaN (已 skip_nans): 0 (解析时已跳过)")
        print(f"  z 值域: {c[:, 2].min():.3f} ~ {c[:, 2].max():.3f} m")
        print(f"  z 有效范围 (0.05~3m): {(c[:, 2] > 0.05).__and__(c[:, 2] < 3.0).sum()} ({100*(c[:,2]>0.05).__and__(c[:,2]<3.0).sum()/len(c):.1f}%)")

        print()
        print("【关键对比】")
        print(f"  深度图 0 值占比: {(d == 0).sum()/d.size*100:.1f}%  → 测量失败/无效")
        print(f"  点云 z=0 占比:   {(c[:, 2] == 0).sum()/len(c)*100:.2f}%  → 点云是否保留0值点?")
        rclpy.shutdown()


def main():
    rclpy.init()
    node = InvalidCheck()
    threading.Timer(15.0, rclpy.shutdown).start()
    try:
        rclpy.spin(node)
    except rclpy.executors.ExternalShutdownException:
        pass


if __name__ == '__main__':
    main()
