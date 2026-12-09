import time
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2
class Rec(Node):
    def __init__(self):
        super().__init__("rec_plan5_top")
        self.b=CvBridge()
        self.w=cv2.VideoWriter("/tmp/plan5_top.mp4", cv2.VideoWriter_fourcc(*"mp4v"), 20.0, (1280,720))
        self.create_subscription(Image,"/classroom_top/view/image_raw",self.cb,10)
    def cb(self,m):
        self.w.write(self.b.imgmsg_to_cv2(m,"bgr8"))
rclpy.init(); n=Rec(); t0=time.time()
while time.time()-t0<200.0:
    rclpy.spin_once(n,timeout_sec=0.05)
n.w.release(); n.destroy_node(); rclpy.shutdown(); print("done")
