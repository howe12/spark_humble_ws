#!/usr/bin/env python3

import os
import sys
import time
import tty, termios

import rclpy
from rclpy.node import Node
from rclpy.logging import get_logger

from geometry_msgs.msg import Twist
from std_msgs.msg import String

class keyboardLoop(Node):
    def __init__(self):
        super().__init__('teleop')
        self.logger = get_logger("teleop")
        self.cmd_pub = self.create_publisher(Twist, "/cmd_vel", 1)
        self.grasp_pub = self.create_publisher(String, "/grasp", 1)

        self.walk_vel_ = 0.1
        self.run_vel_ = 0.5
        self.yaw_rate_ = 0.5
        self.yaw_rate_run_ = 1.0

        self.speed = 0.0
        self.turn = 0.0

        max_tv = 0
        max_rv = 0

        self.msg = String()
        self.cmd = Twist()

        print ("使用[WASD]控制机器人")
        print ("按[g]抓取水源")
        print ("按[G]抓取第二L水源")
        print ("按[h]放下物体到第一L")
        print ("按[q]退出" )

        while True:
            # linux下读取键盘按键
            fd = sys.stdin.fileno()
            turn =0
            old_settings = termios.tcgetattr(fd)
            #不产生回显效果
            old_settings[3] = old_settings[3] & ~termios.ICANON & ~termios.ECHO
            try :
                tty.setraw( fd )
                ch = sys.stdin.read( 1 )
            finally :
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
            # ch代表获取的键盘按键
            if ch == 'g':
                self.msg.data = '0'
                self.grasp_pub.publish(self.msg)
                self.speed = 0
                self.turn = 0
            elif ch == 'h':
                self.msg.data = '1'
                self.grasp_pub.publish(self.msg)
                self.speed = 0
                self.turn = 0
            elif ch == "G":
                self.msg.data = '2'
                self.grasp_pub.publish(self.msg)
                self.speed = 0
                self.turn = 0
            elif ch == "w":
                max_tv = self.walk_vel_
                self.speed = 1
                self.turn = 0
            elif ch == "s":
                max_tv = self.walk_vel_
                self.speed = -1
                self.turn = 0
            elif ch == "a":
                max_rv = self.yaw_rate_
                self.speed = 0
                self.turn = 1
            elif ch == "d":
                max_rv = self.yaw_rate_
                self.speed = 0
                self.turn = -1
            elif ch == "W":
                max_tv = self.run_vel_
                self.speed = 1
                self.turn = 0
            elif ch == "S":
                max_tv = self.run_vel_
                self.speed = -1
                self.turn = 0
            elif ch == "A":
                max_rv = self.yaw_rate_run_
                self.speed = 0
                self.turn = 1
            elif ch == "D":
                max_rv = self.yaw_rate_run_
                self.speed = 0
                self.turn = -1
            elif ch == "q":
                exit()
            else:
                self.speed = 0
                self.turn = 0
            self.cmd.linear.x = float(self.speed * max_tv)
            self.cmd.angular.z = float(self.turn * max_rv)
            # print(self.speed * max_tv, self.turn * max_rv)
            self.cmd_pub.publish(self.cmd)
        

def main():
    rclpy.init()
    node = keyboardLoop()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        self.logger.info("Shutting down")

    node.destroy_node()
    rclpy.shutdown()

if __name__ == "__main__":
    main()

