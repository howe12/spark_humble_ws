# Sunshine + Moonlight 低延迟远程操作部署手册

更新时间：2026-12-12  
适用场景：在另一台 Ubuntu 主机 / 另一个 Wi-Fi / 另一台客户端上，快速复现 Spark 的低延迟远程显示与控制。

---

## 1. 先理解这套东西的术语

```text
Sunshine   运行在机器人/被控主机上的“串流服务端”
Moonlight  运行在你的电脑/手机上的“客户端”
Pairing    配对，不是普通登录；由 Moonlight 生成 PIN，在 Sunshine 网页输入
Host       被控主机，例如 Spark
Client     你手里的电脑、手机、平板
```

不是“把 VNC 换个名字”，而是：

```text
Sunshine 抓取桌面
→ Intel/AMD/NVIDIA GPU 或 CPU 编码视频
→ Moonlight 解码显示
→ 键鼠/手柄回传
```

适合 Gazebo、RViz、桌面操作；不适合传文件、剪贴板、服务器管理。  
VNC 仍然保留作为管理/回退通道。

---

## 2. 目标环境检查

在 Host 上执行：

```bash
echo "USER=$USER"
echo "HOME=$HOME"
echo "DISPLAY=$DISPLAY"
echo "XDG_SESSION_TYPE=$XDG_SESSION_TYPE"
who
ls /tmp/.X11-unix
```

要求：

```text
桌面会话是 X11，不是 Wayland
有 :0 显示
当前用户能访问 Xauthority
```

如果 `XDG_SESSION_TYPE=wayland`，最简单的办法是登录时选择 “Ubuntu on Xorg”。

检查网络：

```bash
ip -brief addr
hostname -I
ping -c 3 <client-ip>
```

要求：

```text
Host 和 Client 在同一局域网，或通过 VPN/路由可达
路由器没有开启 AP isolation / 客户端隔离
```

---

## 3. 安装 Sunshine

### 3.1 选择架构

```bash
uname -m
```

- `x86_64` → `Sunshine_*_x86_64.AppImage`
- `aarch64` → `Sunshine_*_aarch64.AppImage`

### 3.2 下载

从 Sunshine Releases 下载对应的 AppImage。本文验证版本：

```text
2026.914.233613
```

示例：

```bash
mkdir -p "$HOME/Applications"
cd "$HOME/Applications"

curl -L --fail \
  -o Sunshine.AppImage \
  https://github.com/LizardByte/Sunshine/releases/download/v2026.914.233613/Sunshine_2026.914.233613_x86_64.AppImage

chmod +x Sunshine.AppImage
```

### 3.3 验证 AppImage

```bash
cd "$HOME/Applications"
./Sunshine.AppImage --appimage-extract-and-run --version
```

能输出版本号即可。

> Ubuntu 22.04 默认没有 `libfuse2`，所以统一使用 `--appimage-extract-and-run`，不要直接双击 AppImage。

---

## 4. 设置 Web 管理账号

```bash
cd "$HOME/Applications"
./Sunshine.AppImage --appimage-extract-and-run \
  --creds spark '换成你的密码'
```

本文当前验证账号：

```text
用户名：spark
密码：spark
```

正式环境请立刻改掉默认密码。

---

## 5. 写 Sunshine 配置

配置文件：

```text
~/.config/sunshine/sunshine.conf
```

先确认显示名称：

```bash
grep 'Detected display' ~/.config/sunshine/sunshine.log | tail -10
```

找到：

```text
Detected display: DP-2 ... connected: true
```

把 `DP-2` 换成你的实际接口名。

写入配置：

```bash
HOST_IP="$(hostname -I | awk '{print $1}')"
OUTPUT_NAME="DP-2"

mkdir -p "$HOME/.config/sunshine"
cat > "$HOME/.config/sunshine/sunshine.conf" <<EOF
capture = x11
encoder = software
output_name = ${OUTPUT_NAME}
resolution = 1920x1080
fps = 60
port = 47989
address = 0.0.0.0
origin_web_ui_allowed = lan
csrf_allowed_origins = https://${HOST_IP}:47990
EOF
```

### 关键字段说明

| 字段 | 作用 | 注意 |
|---|---|---|
| `capture=x11` | 用 X11 抓屏 | AppImage 用户态最稳；KMS 需要权限 |
| `encoder=software` | 先用 CPU 编码 | 兼容性最好；CPU 占用高 |
| `output_name` | 指定显示器 | 必须与 Sunshine 日志里的接口名一致 |
| `resolution` | 串流分辨率 | 1080p 或先 720p |
| `fps` | 帧率 | 30 / 60 |
| `address=0.0.0.0` | 监听所有网卡 | 局域网访问必需 |
| `origin_web_ui_allowed=lan` | 允许局域网打开 Web UI | 否则只能 localhost |
| `csrf_allowed_origins` | 允许从 LAN IP 提交 PIN | 不加会报 CSRF Protection Error |

如果 Host IP 变了，必须同步改 `csrf_allowed_origins`。

---

## 6. 启动 Sunshine

```bash
cd "$HOME/Applications"

setsid env \
  DISPLAY=:0 \
  XAUTHORITY="$HOME/.Xauthority" \
  XDG_RUNTIME_DIR="/run/user/$(id -u)" \
  ./Sunshine.AppImage --appimage-extract-and-run \
  > /tmp/sunshine.log 2>&1 < /dev/null &
```

检查端口：

```bash
ss -lntp | grep -E '47984|47989|47990|48010'
```

正常应看到：

```text
47984/tcp
47989/tcp
47990/tcp
48010/tcp
```

Web UI：

```text
https://<HOST_IP>:47990
```

浏览器会提示自签名证书，选择继续访问。

### 常见日志

```text
Failed to gain CAP_SYS_ADMIN
```
用户态 AppImage 不能做 KMS 抓屏，已用 `capture=x11` 时这不是致命错误。

```text
No gamepad input is available
```
`/dev/uinput` 权限不足；键盘/鼠标通常还能用，手柄可能需要 root 安装 udev 规则。

```text
Found H.264 encoder: libx264 [software]
```
当前用 CPU 编码。

---

## 7. 开机自启

推荐用户级桌面自启，不要用需要 root 的 systemd 服务。

文件：

```text
~/.config/autostart/sunshine.desktop
```

内容：

```ini
[Desktop Entry]
Type=Application
Name=Sunshine
Comment=Low-latency game stream host for Moonlight
Exec=/usr/bin/env DISPLAY=:0 XAUTHORITY=/home/你的用户名/.Xauthority XDG_RUNTIME_DIR=/run/user/1000 /home/你的用户名/Applications/Sunshine.AppImage --appimage-extract-and-run
X-GNOME-Autostart-enabled=true
NoDisplay=false
```

把路径和 UID 换成目标机器实际值：

```bash
id -u
echo "$HOME"
```

验证：

```bash
ls -l ~/.config/autostart/sunshine.desktop
```

重新登录桌面后，Sunshine 应自动启动。

---

## 8. 安装 Moonlight 客户端

客户端平台：

```text
Windows / macOS / Linux
Android / iOS / iPadOS
Apple TV
```

下载：

```text
https://moonlight-stream.org/
```

### 配对步骤

1. 确保 Host 和 Client 同一网络。
2. Moonlight 添加 Host：

```text
<HOST_IP>
```

3. Moonlight 显示 4 位 PIN。
4. 浏览器打开：

```text
https://<HOST_IP>:47990
```

5. 登录 Sunshine 账号。
6. 顶部点击 **PIN**。
7. 输入 Moonlight 的 PIN，点 **Send**。
8. 配对成功后，Moonlight 出现 Host，点击进入 Desktop。

### 如果报 409

```text
A pairing session with this uniqueid already exists
```

处理：

```text
Moonlight 删除 Host
完全退出 Moonlight
重启 Sunshine
重新添加 Host
重新取 PIN 再配对
```

不要连续点重试。

### 如果报 CSRF

```text
CSRF Protection Error
```

处理：

```text
确认 csrf_allowed_origins 包含当前完整访问地址
例如 https://192.168.0.10:47990
重启 Sunshine
刷新浏览器
```

---

## 9. 网络与防火墙

同一局域网最简单。至少确认：

```text
TCP 47984
TCP 47989
TCP 47990
TCP 48010
```

如果启用了 UFW：

```bash
sudo ufw allow 47984/tcp
sudo ufw allow 47989/tcp
sudo ufw allow 47990/tcp
sudo ufw allow 48010/tcp
```

> 不同 Sunshine 版本可能还使用 UDP 端口；以当前版本日志和官方文档为准。

不要直接把 47990 暴露到公网。  
需要远程访问时，优先：

```text
Tailscale
WireGuard
ZeroTier
```

---

## 10. 性能调优顺序

### 10.1 先保底

```text
capture=x11
encoder=software
1280x720 或 1920x1080
30 或 60 fps
```

如果画面卡：

```text
1920x1080@60 → 1280x720@30
```

### 10.2 再试硬件编码

有 Intel/AMD/NVIDIA GPU 时，将：

```text
encoder = software
```

改为对应编码器：

```text
quicksync   Intel
vaapi       Intel/AMD
nvenc       NVIDIA
```

改完重启 Sunshine，看日志是否找到硬件编码器。  
失败就回退 `software`。

### 10.3 有 root 时可做系统安装

```bash
sudo /path/to/Sunshine.AppImage --install
```

这会安装 udev 规则和 service，可能改善：

- `/dev/uinput` 权限；
- 手柄/键鼠注入；
- KMS 抓屏；
- 硬件编码权限。

但会引入系统级服务，换环境时不如 AppImage + autostart 可移植。

---

## 11. 快速复制到另一台机器的检查清单

```text
[ ] Ubuntu 桌面是 X11
[ ] 有 :0 显示
[ ] 下载对应架构 AppImage
[ ] chmod +x
[ ] --appimage-extract-and-run --version 成功
[ ] --creds 设置账号
[ ] 配置 capture=x11
[ ] 配置 output_name 为实际显示器
[ ] 配置 csrf_allowed_origins 为当前 IP
[ ] 启动后 47984/47989/47990/48010 监听
[ ] Web UI 可以打开
[ ] Moonlight 添加 IP
[ ] PIN 配对成功
[ ] 进入 Desktop 有画面
[ ] 键鼠可控制
[ ] 重启桌面后 Sunshine 自启
[ ] 记录 Host IP 和版本
```

---

## 12. 当前 Spark 的已验证配置

```text
Host: spark
IP: 192.168.0.10
OS: Ubuntu 22.04
Display: X11, DP-2
Sunshine: 2026.914.233613 AppImage
Capture: x11
Encoder: software
Resolution: 1920x1080
FPS: 60
Web UI: https://192.168.0.10:47990
VNC fallback: 5900
```

当前限制：

```text
没有启用 Quick Sync 硬件编码
没有 root 安装 udev/service
手柄不可用
键盘/鼠标依赖 X11
```

如果换环境后只能看到桌面但键鼠无效，优先检查 `/dev/uinput` 权限和是否用 root 执行过 `--install`。

---

## 13. 与 VNC 的关系

```text
Sunshine + Moonlight：日常低延迟操作 Gazebo/RViz
VNC：管理、排障、传文件、Sunshine 故障时回退
```

两者可以同时保留，但不要同时高负载使用。

VNC 优化参数参考：

```text
-xdamage -ncache 10 -defer 10 -wait 10
```

---

## 14. 最短可复制版本

如果你只想在另一台 Ubuntu 上快速跑起来：

```bash
# 1. 变量
HOST_IP="$(hostname -I | awk '{print $1}')"
OUTPUT_NAME="DP-2"          # 按实际情况修改
SUNSHINE="$HOME/Applications/Sunshine.AppImage"

# 2. 下载并验证
mkdir -p "$HOME/Applications"
# 按架构下载 AppImage 到 $SUNSHINE
chmod +x "$SUNSHINE"
"$SUNSHINE" --appimage-extract-and-run --version

# 3. 账号
"$SUNSHINE" --appimage-extract-and-run --creds spark 'change-me'

# 4. 配置
mkdir -p "$HOME/.config/sunshine"
cat > "$HOME/.config/sunshine/sunshine.conf" <<EOF
capture = x11
encoder = software
output_name = ${OUTPUT_NAME}
resolution = 1920x1080
fps = 60
port = 47989
address = 0.0.0.0
origin_web_ui_allowed = lan
csrf_allowed_origins = https://${HOST_IP}:47990
EOF

# 5. 启动
setsid env DISPLAY=:0 XAUTHORITY="$HOME/.Xauthority" \
  XDG_RUNTIME_DIR="/run/user/$(id -u)" \
  "$SUNSHINE" --appimage-extract-and-run \
  > /tmp/sunshine.log 2>&1 < /dev/null &

# 6. 检查
ss -lntp | grep -E '47984|47989|47990|48010'
```

然后在客户端 Moonlight 添加 `$HOST_IP`，用 Web UI 的 PIN 页面完成配对。
