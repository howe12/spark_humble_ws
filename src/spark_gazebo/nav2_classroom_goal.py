#!/usr/bin/env python3
"""Send a short set of Nav2 goals in the classroom map."""
import math
import time

from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
import rclpy


def yaw_to_quat(yaw):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


def pose(nav, x, y, yaw):
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.header.stamp = nav.get_clock().now().to_msg()
    p.pose.position.x = x
    p.pose.position.y = y
    q = yaw_to_quat(yaw)
    p.pose.orientation.x = q[0]
    p.pose.orientation.y = q[1]
    p.pose.orientation.z = q[2]
    p.pose.orientation.w = q[3]
    return p


def main():
    rclpy.init()
    nav = BasicNavigator()
    nav.set_parameters([rclpy.parameter.Parameter('use_sim_time', value=True)])

    # Robot starts at map (0, 0), facing +Y.
    nav.setInitialPose(pose(nav, 0.0, -4.2, math.pi / 2.0))
    nav.waitUntilNav2Active()

    goals = [
        (2.9, 3.0, math.pi / 2.0),
        (0.0, 3.0, math.pi),
        (2.9, -4.2, -math.pi / 2.0),
        (0.0, -4.2, math.pi),
    ]
    for i, (x, y, yaw) in enumerate(goals):
        print(f'[goal {i}] ({x:.2f}, {y:.2f}) yaw={yaw:.2f}', flush=True)
        nav.goToPose(pose(nav, x, y, yaw))
        while not nav.isTaskComplete():
            time.sleep(0.2)
        result = nav.getResult()
        print(f'[goal {i}] result={result}', flush=True)
        if result != TaskResult.SUCCEEDED:
            break
    nav.lifecycleShutdown()
    nav.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
