#!/usr/bin/env python3
"""Drive one rectangular loop around the classroom desk block.

Waypoints are in the odom frame, with the robot starting at (0, 0).
"""
import math
import time

import rclpy
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node


def norm(a):
    while a > math.pi:
        a -= 2.0 * math.pi
    while a < -math.pi:
        a += 2.0 * math.pi
    return a


def yaw_of(q):
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


class ClassroomLoop(Node):
    def __init__(self):
        super().__init__('classroom_loop_driver')
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(Odometry, '/odom', self.cb_odom, 20)
        self.x = 0.0
        self.y = 0.0
        self.yaw = 0.0
        self.have = False
        self.legs = [
            (math.pi, 3.1),        # back aisle: left
            (math.pi / 2.0, 7.4),  # left aisle: forward
            (0.0, 6.2),            # front aisle: right
            (-math.pi / 2.0, 7.4), # right aisle: backward
            (math.pi, 3.1),        # back aisle: left to start
        ]
        self.leg = 0
        self.state = 'turn'
        self.start_xy = None
        self.start = time.time()
        self.done = False
        self.create_timer(0.05, self.control)
        self.get_logger().info('classroom loop start')

    def cb_odom(self, msg):
        p = msg.pose.pose.position
        self.x = p.x
        self.y = p.y
        self.yaw = yaw_of(msg.pose.pose.orientation)
        self.have = True

    def control(self):
        if not self.have or self.done:
            return
        if self.leg >= len(self.legs):
            self.pub.publish(Twist())
            self.done = True
            self.get_logger().info('classroom loop done')
            return
        target_h, dist = self.legs[self.leg]
        err = norm(target_h - self.yaw)
        cmd = Twist()
        if self.state == 'turn':
            if abs(err) < 0.04:
                self.state = 'drive'
                self.start_xy = (self.x, self.y)
                self.get_logger().info(
                    f'leg {self.leg} start ({self.x:.2f}, {self.y:.2f})')
            else:
                cmd.angular.z = max(-0.6, min(0.6, 1.5 * err))
        if self.state == 'drive':
            sx, sy = self.start_xy
            traveled = math.hypot(self.x - sx, self.y - sy)
            rem = dist - traveled
            if rem < 0.03:
                cmd.linear.x = 0.0
                cmd.angular.z = 0.0
                self.get_logger().info(
                    f'leg {self.leg} done ({self.x:.2f}, {self.y:.2f})')
                self.leg += 1
                self.state = 'turn'
                self.start_xy = None
            else:
                cmd.linear.x = max(0.05, min(0.30, 0.7 * rem))
                cmd.angular.z = max(-0.30, min(0.30, 1.2 * err))
        self.pub.publish(cmd)
        if time.time() - self.start > 160.0:
            self.get_logger().warn('timeout')
            self.pub.publish(Twist())
            self.done = True


def main():
    rclpy.init()
    node = ClassroomLoop()
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.05)
    finally:
        node.pub.publish(Twist())
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
