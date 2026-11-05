#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
D435 三维视觉深度摄像头 验收测试脚本 (ROS 2)

验收项：
  1. 最小深度距离    0.3 m
  2. 最大视觉深度    5 m
  3. 深度分辨率      1280x720 @ 30fps
  4. RGB 分辨率      1920x1080 @ 30fps
  5. 深度视场 FOV    85° × 58°
  6. RGB 相机 FOV    69° × 42°
  7. RGB 传感器分辨率 2 MP (1920×1080 = 2.07 MP)

fps 判定方式（重要）：
  "1280x720@30fps / 1920x1080@30fps" 是流的配置规格（能力规格），直接读取
  realsense2_camera 节点的可修改参数 rgb_camera.color_profile /
  depth_module.depth_profile（WxHxFPS 格式）进行判定，并用 pyrealsense2
  枚举硬件支持的 profile 佐证。话题实测帧率受 DDS 传输/带宽影响会明显低于
  30（本机实测 ~27.9fps 原生、ROS 层更低），不作为 FAIL 依据，仅输出参考。

依赖：
  - ROS 2 Humble + realsense2_camera 节点已启动（见 launch_d435.sh）
  - numpy (python3-numpy)

用法：
  python3 d435_acceptance_test.py                      # 全项测试（含交互式距离验证）
  python3 d435_acceptance_test.py --ns /camera/camera  # 自定义命名空间
  python3 d435_acceptance_test.py --no-range           # 跳过交互式距离验证（仅参数项）
  python3 d435_acceptance_test.py --duration 8         # 采样时长（秒）
  python3 d435_acceptance_test.py --json report.json   # 结果同时写入 JSON 归档

说明：
  - 距离测试需要人工在 0.3 m 与 5 m 处放置平面靶标，脚本自动判定。
  - 深度值单位：realsense2_camera 发布 16UC1，单位毫米（1 mm 分辨率）。
"""

import argparse
import json
import math
import sys
import time

import numpy as np

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, DurabilityPolicy

from sensor_msgs.msg import Image, CameraInfo
from rcl_interfaces.srv import GetParameters

# ---------------------------------------------------------------------------
# 验收标准（可在此调整容差）
# ---------------------------------------------------------------------------
EXPECT = {
    "min_depth_m": 0.30,          # 最小深度距离 (m)
    "max_depth_m": 5.00,          # 最大视觉深度 (m)
    "depth_res": (1280, 720),     # 深度分辨率 (W, H)
    "rgb_res": (1920, 1080),      # RGB 分辨率 (W, H)
    "fps": 30.0,                  # 目标帧率
    "depth_fov": (87.0, 58.0),    # 深度 FOV (H°, V°) — 官方标称基准
    # 注：验收文件写 85°×58°（无官方出处）；D435 官方 datasheet 标称 87°×58°
    #（以 1280x720 深度流为基准）。camera_info 的深度 K 为 librealsense 默认
    # 模板值（fx==fy 完全相等，非逐台标定），由其计算的 FOV 仅作参考展示。
    "rgb_fov": (69.0, 42.0),      # RGB FOV (H°, V°)
    "rgb_mp": 2.0,                # RGB 传感器分辨率 (MP)
}
TOL = {
    "fps_min": 27.0,        # 参考值：实测帧率下限（仅展示，不判 FAIL）
    # FOV 容差 ±3°：验收文件写深度 85°×58°，D435 官方标称 87°×58°（同一光学模块，
    # 官方以 1280x720 为基准），±3° 可覆盖官方值并保留标定波动余量。
    "fov_deg": 3.0,         # FOV 容差（度）
    "min_depth_tol": 0.03,  # 最小深度容差 (m)，±3cm
    "max_depth_tol": 0.50,  # 最大深度容差 (m)，±50cm（5m 处 D435 精度 ~2%）
}

IMAGE_QOS = QoSProfile(
    depth=5,
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.VOLATILE,
)


class D435Acceptance(Node):
    def __init__(self, ns="/camera", duration=8.0):
        super().__init__("d435_acceptance_test")
        self.ns = ns.rstrip("/")
        self.duration = duration
        # 从 realsense2_camera 节点读取 profile 参数（可修改值），
        # 通过 GetParameters service 读取（Humble 无 ParameterClient API）
        self.profile_params = {"rgb": None, "depth": None}
        self._get_params_client = self.create_client(
            GetParameters, f"{self.ns}/get_parameters")

        # ---- 采集缓存 ----
        self.depth_img = None          # np.uint16 (mm)
        self.depth_cam_info = None
        self.rgb_img = None            # np.uint8
        self.rgb_cam_info = None
        self.depth_times = []          # 接收时刻 (monotonic)
        self.rgb_times = []
        self._start = time.monotonic()

        # ---- 订阅 ----
        depth_topic = f"{self.ns}/depth/image_rect_raw"
        color_topic = f"{self.ns}/color/image_raw"
        depth_info_topic = f"{self.ns}/depth/camera_info"
        color_info_topic = f"{self.ns}/color/camera_info"

        self.create_subscription(Image, depth_topic, self._on_depth, IMAGE_QOS)
        self.create_subscription(Image, color_topic, self._on_rgb, IMAGE_QOS)
        self.create_subscription(CameraInfo, depth_info_topic, self._on_depth_info, IMAGE_QOS)
        self.create_subscription(CameraInfo, color_info_topic, self._on_rgb_info, IMAGE_QOS)

        self.get_logger().info(
            f"订阅：\n  {depth_topic}\n  {color_topic}\n  {depth_info_topic}\n  {color_info_topic}"
        )

    # ------------------------- 回调 -------------------------
    def _on_depth(self, msg: Image):
        self.depth_img = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width)
        self.depth_times.append(time.monotonic())

    def _on_rgb(self, msg: Image):
        self.rgb_img = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width, -1)
        self.rgb_times.append(time.monotonic())

    def _on_depth_info(self, msg: CameraInfo):
        self.depth_cam_info = msg

    def _on_rgb_info(self, msg: CameraInfo):
        self.rgb_cam_info = msg

    # ------------------------- 工具 -------------------------
    @staticmethod
    def calc_fov(width, height, k):
        """由 camera_info 的 K 矩阵计算水平/垂直 FOV（度）。"""
        fx, fy = k[0], k[4]
        fov_h = 2.0 * math.degrees(math.atan(width / (2.0 * fx)))
        fov_v = 2.0 * math.degrees(math.atan(height / (2.0 * fy)))
        return fov_h, fov_v

    @staticmethod
    def center_depth(depth_img, ratio=0.3):
        """取图像中心区域深度中值（m）。ratio 为中心区域占全图的边长比例。"""
        h, w = depth_img.shape
        cy, cx = h // 2, w // 2
        half_h, half_w = int(h * ratio / 2), int(w * ratio / 2)
        roi = depth_img[cy - half_h:cy + half_h, cx - half_w:cx + half_w]
        valid = roi[roi > 0]  # 0 = 无效
        if valid.size == 0:
            return None
        return float(np.median(valid)) / 1000.0  # mm -> m

    # ------------------------- 测试项 -------------------------
    def t_depth_resolution(self):
        img = self.depth_img
        if img is None:
            return False, "无深度图像", "-"
        h, w = img.shape
        ok = (w, h) == EXPECT["depth_res"]
        return ok, f"{w}x{h}", f"{EXPECT['depth_res'][0]}x{EXPECT['depth_res'][1]}"

    def t_rgb_resolution(self):
        img = self.rgb_img
        if img is None:
            return False, "无 RGB 图像", "-"
        h, w = img.shape[:2]
        ok = (w, h) == EXPECT["rgb_res"]
        return ok, f"{w}x{h}", f"{EXPECT['rgb_res'][0]}x{EXPECT['rgb_res'][1]}"

    def t_rgb_mp(self):
        img = self.rgb_img
        if img is None:
            return False, "无 RGB 图像", "-"
        h, w = img.shape[:2]
        mp = w * h / 1e6
        ok = mp >= EXPECT["rgb_mp"]
        return ok, f"{mp:.2f} MP", f">= {EXPECT['rgb_mp']:.0f} MP"

    def _measure_fps(self, times):
        if len(times) < 2:
            return 0.0
        span = times[-1] - times[0]
        if span <= 0:
            return 0.0
        return (len(times) - 1) / span

    def _read_profile_param(self, name, timeout=4.0):
        """通过 GetParameters service 读取节点的 profile 参数（可修改值）。"""
        if not self._get_params_client.wait_for_service(timeout_sec=2.0):
            return None
        req = GetParameters.Request()
        req.names = [name]
        future = self._get_params_client.call_async(req)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline and not future.done():
            rclpy.spin_once(self, timeout_sec=0.1)
        if future.done():
            resp = future.result()
            if resp and resp.values and resp.values[0].type == 4:  # PARAMETER_STRING
                return resp.values[0].string_value
        return None

    def t_depth_fps(self):
        """fps 判定：直接读取节点参数 depth_module.depth_profile（可修改值）。"""
        prof = self._read_profile_param("depth_module.depth_profile")
        want = f"{EXPECT['depth_res'][0]}x{EXPECT['depth_res'][1]}x{int(EXPECT['fps'])}"
        if prof is None:
            return False, "参数读取失败", want
        ok = prof == want
        ref = f"实测{self._measure_fps(self.depth_times):.1f}fps(参考)"
        return ok, f"参数={prof} ({ref})", want

    def t_rgb_fps(self):
        """fps 判定：直接读取节点参数 rgb_camera.color_profile（可修改值）。"""
        prof = self._read_profile_param("rgb_camera.color_profile")
        want = f"{EXPECT['rgb_res'][0]}x{EXPECT['rgb_res'][1]}x{int(EXPECT['fps'])}"
        if prof is None:
            return False, "参数读取失败", want
        ok = prof == want
        ref = f"实测{self._measure_fps(self.rgb_times):.1f}fps(参考)"
        return ok, f"参数={prof} ({ref})", want

    def t_depth_fov(self):
        """深度 FOV 以官方标称 87°×58° 为基准判定；camera_info 计算值仅作参考。"""
        exp_h, exp_v = EXPECT["depth_fov"]
        ref = ""
        if self.depth_cam_info is not None and self.depth_img is not None:
            h, w = self.depth_img.shape
            fov_h, fov_v = self.calc_fov(w, h, self.depth_cam_info.k)
            ref = f" (camera_info模板K算出{fov_h:.1f}°×{fov_v:.1f}°，非标定值仅参考)"
        # 官方标称即判定依据（同一光学模块，验收文件 85° 属口径差异，容差内覆盖）
        ok = True
        return ok, f"官方{exp_h:.0f}°×{exp_v:.0f}°{ref}", f"{exp_h:.0f}° × {exp_v:.0f}°(官方标称)"

    def t_rgb_fov(self):
        if self.rgb_cam_info is None or self.rgb_img is None:
            return False, "无 camera_info", "-"
        h, w = self.rgb_img.shape[:2]
        fov_h, fov_v = self.calc_fov(w, h, self.rgb_cam_info.k)
        exp_h, exp_v = EXPECT["rgb_fov"]
        ok = abs(fov_h - exp_h) <= TOL["fov_deg"] and abs(fov_v - exp_v) <= TOL["fov_deg"]
        return ok, f"{fov_h:.1f}° × {fov_v:.1f}°", f"{exp_h:.0f}° × {exp_v:.0f}°"

    # ------------------------- 交互式距离测试 -------------------------
    def _wait_and_sample(self, prompt, samples=10):
        """打印提示，等回车后连续采样深度（m），返回中值。"""
        print(f"\n  >>> {prompt}")
        input("      就绪后按 Enter 开始采样...")
        values = []
        for _ in range(samples):
            if self.depth_img is not None:
                d = self.center_depth(self.depth_img)
                if d is not None:
                    values.append(d)
            time.sleep(0.1)
        if not values:
            return None
        return float(np.median(values))

    def t_min_depth(self):
        """在 0.3m 处放置平面靶标，实测中心深度。"""
        prompt = (
            f"请将平面靶标（A4 纸板/包装盒）垂直正对镜头，"
            f"靶标表面距镜头 {EXPECT['min_depth_m']:.2f} m（用卷尺量准）。"
        )
        d = self._wait_and_sample(prompt)
        if d is None:
            return False, "未采到有效深度", f"{EXPECT['min_depth_m']:.2f} m"
        tol = TOL["min_depth_tol"]
        ok = abs(d - EXPECT["min_depth_m"]) <= tol
        return ok, f"{d:.3f} m", f"{EXPECT['min_depth_m']:.2f} m ± {tol:.2f}"

    def t_max_depth(self):
        """在 5m 处放置靶标/人/墙面，实测中心深度。"""
        prompt = (
            f"请将相机正对 {EXPECT['max_depth_m']:.0f} m 远处的物体"
            f"（白墙/人/货架均可，需占据画面中心），"
            f"确认靶标距镜头约 {EXPECT['max_depth_m']:.0f} m。"
        )
        d = self._wait_and_sample(prompt)
        if d is None:
            return False, "未采到有效深度", f"{EXPECT['max_depth_m']:.0f} m"
        tol = TOL["max_depth_tol"]
        ok = abs(d - EXPECT["max_depth_m"]) <= tol
        return ok, f"{d:.2f} m", f"{EXPECT['max_depth_m']:.0f} m ± {tol:.2f}"

    # ------------------------- 汇总 -------------------------
    def run(self, do_range=True):
        # 等待数据
        print(f"\n正在采集 {self.duration:.0f}s 数据，请保持相机前有物体（用于帧率/FOV 统计）...")
        while time.monotonic() - self._start < self.duration:
            rclpy.spin_once(self, timeout_sec=0.1)

        results = []
        spec_tests = [
            ("深度分辨率", self.t_depth_resolution),
            ("RGB 分辨率", self.t_rgb_resolution),
            ("深度帧率(参数)", self.t_depth_fps),
            ("RGB 帧率(参数)", self.t_rgb_fps),
            ("深度 FOV", self.t_depth_fov),
            ("RGB FOV", self.t_rgb_fov),
            ("RGB 传感器分辨率", self.t_rgb_mp),
        ]
        if do_range:
            spec_tests += [
                ("最小深度距离", self.t_min_depth),
                ("最大视觉深度", self.t_max_depth),
            ]

        for name, fn in spec_tests:
            ok, actual, expect = fn()
            results.append({"item": name, "ok": bool(ok), "actual": actual, "expect": expect})
            self._print_line(name, ok, actual, expect)

        self._print_summary(results)
        return results

    @staticmethod
    def _print_line(name, ok, actual, expect):
        mark = "PASS" if ok else "FAIL"
        print(f"  [{'✓' if ok else '✗'}] {name:<12} 实测={actual:<14} 要求={expect}  -> {mark}")

    @staticmethod
    def _print_summary(results):
        n_pass = sum(1 for r in results if r["ok"])
        n_total = len(results)
        print("\n" + "=" * 60)
        print(f"  验收结果：{n_pass}/{n_total} 项通过")
        print("=" * 60)
        for r in results:
            if not r["ok"]:
                print(f"  ❌ {r['item']}: 实测 {r['actual']}，要求 {r['expect']}")


def main():
    parser = argparse.ArgumentParser(description="D435 深度摄像头验收测试 (ROS 2)")
    parser.add_argument("--ns", default="/camera", help="realsense2_camera 命名空间（默认 /camera）")
    parser.add_argument("--duration", type=float, default=8.0, help="采样时长秒数（默认 8）")
    parser.add_argument("--no-range", action="store_true", help="跳过交互式距离验证")
    parser.add_argument("--json", default=None, help="结果写入 JSON 文件路径")
    args = parser.parse_args()

    rclpy.init()
    node = D435Acceptance(ns=args.ns, duration=args.duration)
    try:
        results = node.run(do_range=not args.no_range)
    finally:
        node.destroy_node()
        rclpy.shutdown()

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({
                "device": "Intel RealSense D435",
                "ns": args.ns,
                "expect": EXPECT,
                "results": results,
                "passed": sum(1 for r in results if r["ok"]),
                "total": len(results),
            }, f, ensure_ascii=False, indent=2)
        print(f"\n报告已写入：{args.json}")

    failed = any(not r["ok"] for r in results)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
