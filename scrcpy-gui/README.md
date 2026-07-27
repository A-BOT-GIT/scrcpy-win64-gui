# scrcpy GUI — 本地可视化启动器

> 一个用 **PyQt6** 写的 Windows 桌面程序，把官方 `scrcpy`（Android 屏幕镜像/控制工具）的命令行参数变成可视化界面，点点选选就能连手机、投屏、录制。
>
> **GUI 不重写 scrcpy，只做"启动器"**：它在后台调用同目录（或系统 PATH）里的官方 `scrcpy.exe`。官方二进制可独立升级，行为与官方完全一致，零维护成本。

---

## 这是什么

`scrcpy` 本身是一个纯命令行工具（出自 Genymobile，[github.com/Genymobile/scrcpy](https://github.com/Genymobile/scrcpy)），参数很多、记不住。本项目就是把那些参数做成图形界面：

- 设备栏自动发现已连接的手机（USB / 无线）
- 6 个功能标签页，覆盖连接、显示、音频、控制、录制、窗口
- 底部**实时命令预览**，改任意选项立刻看到将要执行的 `scrcpy ...` 命令
- 点「启动」直接拉起本地 `scrcpy.exe`
- 配置可存为**预设**（JSON），一键加载

本程序与 `scrcpy-win64-v4.0` 发布包放在一起即可直接使用，无需另外下载。

---

## 功能特性

### 🔌 连接
- 设备下拉框自动列出 `adb devices`（USB 与已无线连接的设备）
- **无线连接（Wi-Fi）**：填 IP + 端口，点「无线连接」自动执行 `adb tcpip 5555` → `adb connect IP:PORT`，拔线即可投屏
- **无线优化预设**：一键套用 `-b 2M -m 800`（Wi-Fi 下官方建议降码率/分辨率保稳定）
- **切回 USB**：用完无线后点一下执行 `adb usb`
- 多屏设备可指定 `--display-id` 投副屏

### 🖼️ 显示
- 视频编解码器：`h264`（默认）/ `h265` / `av1`
- 最大尺寸 `-m`、码率 `-b`（Mbps）、帧率上限 `--max-fps`
- 裁剪 `--crop W:H:X:Y`、捕获方向锁定 `--capture-orientation`
- 关闭视频（仅音频）`--no-video`

### 🔊 音频（需 Android 11+）
- 转发音频开关（默认开）
- 不播放（`--no-audio-playback`）、音频编解码器（opus/aac/flac）、码率、缓冲 ms

### 🎮 控制
- 启用控制、OTG 模式（无需投屏即可操控）
- 键盘 / 鼠标模拟（`sdk` 或 `uhid` 物理设备）、游戏手柄 `--gamepad=uhid`
- 显示触摸点、关闭设备屏幕、保持唤醒、关闭时关机

### ⏺️ 录制
- 启用录制 `--record`，输出 MP4 / MKV
- 配合「窗口 → 无窗口」即可后台录像（仅录制不显示画面）

### 🪟 窗口
- 启动即全屏 `-f`、置顶 `--always-on-top`、无边框、无窗口（仅录制/音频）
- 自定义窗口标题、渲染适配（letterbox/stretched/unscaled）
- 指定窗口 X/Y/宽/高

---

## 界面结构

```
┌───────────────────────────────────────────────────────────┐
│ 设备 [下拉/刷新]  无线IP [____] :[5555] [无线连接]          │  ← 设备栏
├───────────────────────────────────────────────────────────┤
│ [连接] [显示] [音频] [控制] [录制] [窗口]   ← 6 个功能标签页 │
├───────────────────────────────────────────────────────────┤
│ 命令预览（实时拼装）                                        │
│ scrcpy --tcpip=192.168.1.10:5555 -b 2M -m 800 ...          │
├───────────────────────────────────────────────────────────┤
│            [保存预设] [加载预设] [切回USB]   [启动 ▶]        │
└───────────────────────────────────────────────────────────┘
```

---

## 目录结构

```
scrcpy-gui/
├── main.py              # 程序入口
├── requirements.txt     # 依赖：PyQt6>=6.6
├── core/
│   ├── adb.py           # 设备发现、tcpip / connect / usb 无线管理
│   ├── launcher.py      # 状态 → scrcpy 参数拼装 + subprocess 拉起
│   └── presets.py       # 配置预设的 JSON 读写
├── ui/
│   └── main_window.py   # PyQt6 主窗口（设备栏 + 6 标签页 + 命令预览）
└── presets/             # 保存的预设 JSON（首次保存时自动创建）
```

`launcher.py` 中的 `find_scrcpy()` 会依次在上级两级目录查找 `scrcpy.exe`，找不到再回退到 PATH——所以把它和 `scrcpy-win64-v4.0` 发布包放一起即可自动定位。

---

## 安装与运行

> 需要 Python 3.12+。本程序已用托管 Python 3.13 + PyQt6 6.11 验证可导入、可编译、拼装逻辑正确。

```bash
cd D:\scrcpy-win64-v4.0\scrcpy-gui
pip install -r requirements.txt     # 安装 PyQt6
python main.py                      # 启动 GUI
```

首次使用：
1. 手机用 USB 连上电脑，开启「USB 调试」（开发者选项）
2. 点「刷新」，设备下拉框出现手机序列号即表示识别成功
3. 按需调整各标签页参数，底部命令预览会实时更新
4. 点「启动 ▶」，scrcpy 窗口弹出，开始投屏

### 无线（Wi-Fi）使用流程
1. 先用 USB 连上手机，点「刷新」确认识别
2. 在设备栏「无线 IP」填手机局域网 IP（可在手机 WLAN 详情查看），端口默认 5555
3. 勾选连接页「启用无线 TCP/IP」与「无线优化预设」（可选）
4. 点「无线连接」→ 程序自动执行 `adb tcpip 5555` 与 `adb connect IP:5555`
5. 看到状态栏「已连接」，**拔掉 USB**，点「启动 ▶」即可无线投屏
6. 用完点「切回 USB」让手机回到 USB 调试模式

---

## 预设

- **保存预设**：把当前所有界面配置存成命名 JSON（弹窗输入名称）
- **加载预设**：从已保存列表一键回填全部控件
- 预设文件位于 `scrcpy-gui/presets/`，可手动备份、复制到其他机器

---

## 打包为单文件 exe

已提供 `build_exe.py`，用 PyInstaller 把整个 GUI 与上级 `scrcpy-win64-v4.0` 发布包（`scrcpy.exe` / `adb.exe` / 依赖 dll / `scrcpy-server`）一并打成**单文件 `scrcpy-gui.exe`**，双击即用，无需安装 Python。

```bash
pip install pyinstaller          # 仅打包时需要
python build_exe.py             # 产物：dist/scrcpy-gui.exe
```

要点：
- 打包后 scrcpy / adb 被解压到 PyInstaller 临时目录，`launcher.find_scrcpy()` / `adb.find_adb()` 已支持从 `sys._MEIPASS` 定位内嵌二进制
- 预设在打包后自动改存用户目录 `~/.scrcpy-gui/presets`（程序目录不可写，需持久化）
- 采用 `--windowed` 模式，无控制台黑框；首次启动需解压到临时目录，略慢属正常

---

## 设计理念

| 选择 | 原因 |
|---|---|
| **启动器而非重写** | scrcpy 由 C 客户端 + Java server 组成，重写成本高且易出 bug；调官方二进制=行为一致、可独立升级 |
| **PyQt6 本地桌面** | 原生窗口、无浏览器依赖、无云端，关掉网也能用；比 Electron 轻量 |
| **参数拼装用列表传递** | `subprocess.Popen([exe, *args])` 直接传参数数组，天然避免 shell 注入 |
| **预设存 JSON** | 通用、可读、易备份 |

---

## 已知限制 / 注意事项

- **音频需 Android 11+**；**摄像头投屏需 Android 12+**（本版未含摄像头页，可后续扩展）
- **小米 / 红米**等机型若报 `INJECT_EVENTS` 权限错误：需在开发者选项开启「USB 调试（安全设置）」并重启手机
- 当前沙箱无显示器，无法实拍 GUI 窗口；代码结构已通过 `py_compile`、导入校验与拼装逻辑冒烟测试
- 仅做了单设备启动；多设备并行、启动后控制台日志捕获等功能为后续可扩展项

---

## 后续可扩展

- ① 多设备并行启动（为每个设备开一个 scrcpy 进程）
- ② 启动后捕获 scrcpy 控制台日志输出到状态栏
- ④ 摄像头投屏页（Android 12+ 的 `--video-source=camera`）
- ⑤ 快捷键自定义、投屏画面缩略图预览

---

## 官方资源

- 仓库：[Genymobile/scrcpy](https://github.com/Genymobile/scrcpy)
- 协议：Apache 2.0
- 本地版本：`scrcpy-win64-v4.0`（v4.0）

> 本项目仅做图形化封装，scrcpy 本身的版权与协议归 Genymobile 所有。请始终从官方仓库获取 scrcpy 二进制，谨防第三方篡改版本。
