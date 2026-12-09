#!/usr/bin/env python3
"""Send a short set of Nav2 goals in the classroom map."""
import math
import sys
import time

from geometry_msgs.msg import PoseStamped
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
import rclpy

# Per-goal wall-clock budget. Observed healthy runs take 14-45s per goal;
# 120s leaves headroom while still bounding a hung Nav2 stack.
GOAL_TIMEOUT_S = 120.0


def yaw_to_quat(yaw):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


def pose(nav, x, y, yaw):
    p = PoseStamped()
    p.header.frame_id = 'map'
    p.header.stamp = rclpy.time.Time().to_msg()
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
    # Give the costmap/TF pipeline a moment to finish warming up before the first goal.
    time.sleep(10.0)

    goals = [
        (2.9, 3.0, math.pi / 2.0),
        (0.0, 3.0, math.pi),
        (2.9, -4.2, -math.pi / 2.0),
        (0.0, -4.2, math.pi),
    ]
    for i, (x, y, yaw) in enumerate(goals):
        print(f'[goal {i}] ({x:.2f}, {y:.2f}) yaw={yaw:.2f}', flush=True)
        nav.goToPose(pose(nav, x, y, yaw))
        # Wait with a hard timeout. If Nav2 is torn down mid-run the action
        # server never replies and isTaskComplete() spins forever otherwise.
        deadline = time.time() + GOAL_TIMEOUT_S
        while not nav.isTaskComplete():
            if time.time() > deadline:
                print(f'[goal {i}] TIMEOUT after {GOAL_TIMEOUT_S:.0f}s — aborting', flush=True)
                nav.lifecycleShutdown()
                nav.destroy_node()
                rclpy.shutdown()
                sys.exit(1)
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
