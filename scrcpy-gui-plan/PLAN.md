# scrcpy GUI 规划文档

> 目标：为 **scrcpy v4.0**（Genymobile 开源 Android 屏幕镜像工具）做一个图形界面，把常用命令行参数可视化，降低使用门槛，同时保留高级选项。
> 官方仓库：https://github.com/Genymobile/scrcpy

---

## 1. 产品定位

GUI 不是重写 scrcpy，而是做一个**启动器（Launcher）**：

- 调用同目录（或系统 `PATH`）里的 `scrcpy.exe` / `scrcpy` 官方二进制；
- 把参数组织成表单，实时拼装命令行并一键启动；
- 官方二进制可单独升级，GUI 与核心解耦。

这样做的好处：始终兼容官方行为、零维护成本、可随时回退到纯命令行。

---

## 2. 技术方案

| 维度 | 推荐 | 备选 | 说明 |
|---|---|---|---|
| 语言/框架 | **Python 3.12 + PyQt6** | Electron / Tauri | PyQt6 跨平台、subprocess 调用最简单、打包体积适中 |
| 调用方式 | `subprocess.Popen(["scrcpy", ...args])` | — | 参数以数组传递，避免 shell 注入 |
| 设备发现 | 解析 `adb devices -l` 输出 | — | 无线连接前先 `adb tcpip 5555` |
| 预设存储 | JSON 文件（`~/.scrcpy-gui/presets/`） | — | 保存/加载常用配置 |
| 打包 | PyInstaller（单文件 exe） | — | 生成 `scrcpy-gui.exe` |

**为什么不内嵌 scrcpy 源码**：scrcpy 是 C 项目，GUI 用 PyQt 重写客户端收益低、维护重；作为启动器调用官方二进制是最优解。

---

## 3. 功能映射（GUI 控件 → scrcpy 参数）

### 3.1 连接（Connection）
| GUI 控件 | scrcpy 参数 | 备注 |
|---|---|---|
| 设备下拉（USB） | `-s <serial>` | 来自 `adb devices` |
| 无线连接 IP:端口 | `--tcpip=IP:PORT` | 默认端口 5555 |
| 自动选 USB / TCPIP | `--select-usb` / `--select-tcpip` | 多设备时 |
| 指定显示 | `--display-id=N` | 多屏设备 |
| 无线优化预设 | `-b 2M -m 800` | Wi-Fi 下自动降码率/分辨率，提升稳定性（见下方说明） |
| 切回 USB | `adb usb` | 无线用完后一键切回有线 |

**无线连接工作流（核心功能，源自官方博客）**：
1. 设备与电脑连同一 Wi-Fi；
2. 查设备 IP（设置 → 关于手机 → 状态）；
3. GUI 自动执行 `adb tcpip 5555` 让设备在 5555 端口监听；
4. GUI 执行 `adb connect IP:5555`；
5. 拔线，运行 scrcpy（v4.0 可用 `--tcpip=IP:PORT` 一步完成 3–4）；
6. 用完点「切回 USB」执行 `adb usb`。

> Wi-Fi 性能弱于 USB，官方建议 `scrcpy -b2M -m800`；GUI 的「无线优化」开关即自动套用该预设。

### 3.2 显示（Video）
| GUI 控件 | scrcpy 参数 |
|---|---|
| 视频编解码器 | `--video-codec=h264\|h265\|av1` |
| 最大尺寸 | `-m N` / `--max-size=N` |
| 视频码率 | `-b 8M` / `--video-bit-rate=8M` |
| 帧率上限 | `--max-fps=N` |
| 裁剪 | `--crop=W:H:X:Y` |
| 捕获方向（锁定） | `--capture-orientation=@0\|@90\|@180\|@270` |
| 客户端方向 | `--orientation=...` |
| 视频编码器 | `--video-encoder=...` |
| 关闭视频 | `--no-video` |

### 3.3 音频（Audio，需 Android 11+）
| GUI 控件 | scrcpy 参数 |
|---|---|
| 转发音频（关） | `--no-audio` |
| 音频编解码器 | `--audio-codec=...` |
| 音频码率 | `--audio-bitrate=...` |
| 不播放音频 | `--no-audio-playback` |
| 缓冲 | `--audio-buffer=200` |

### 3.4 控制（Control）
| GUI 控件 | scrcpy 参数 |
|---|---|
| 禁用控制 | `--no-control` |
| 键盘模拟 | `--keyboard=uhid\|sdk`（`-K`=uhid） |
| 鼠标模拟 | `--mouse=uhid\|sdk` |
| OTG 模式 | `--otg` |
| 游戏手柄 | `--gamepad=uhid`（`-G`） |
| 显示触摸点 | `--show-touches` |
| 关闭设备屏幕 | `--turn-screen-off` |
| 保持唤醒 | `--stay-awake` |
| 关闭时关机 | `--power-off-on-close` |

### 3.5 录制（Recording）
| GUI 控件 | scrcpy 参数 |
|---|---|
| 启用录制 | `--record=文件.mp4` |
| 格式 | `--record-format=mp4\|mkv` |
| 录制方向 | `--record-orientation=...` |
| 仅录制不显示 | `--no-window --record=...` |

### 3.6 窗口（Window）
| GUI 控件 | scrcpy 参数 |
|---|---|
| 启动即全屏 | `--fullscreen` / `-f` |
| 置顶 | `--always-on-top` |
| 无边框 | `--window-borderless` |
| 窗口标题 | `--window-title=...` |
| 位置/尺寸 | `--window-x/y/width/height` |
| 渲染适配 | `--render-fit=letterbox\|stretched\|unscaled` |
| 禁用屏保 | `--disable-screensaver` |
| 无窗口（仅录制/音频） | `--no-window` |

---

## 4. 界面结构

```
┌─────────────────────────────────────────────────────────┐
│ 标题栏: scrcpy GUI  v4.0        [菜单: 预设/关于]          │
├─────────────────────────────────────────────────────────┤
│ 设备栏: [设备下拉▾] [刷新]  无线: [IP:端口] [连接]         │
├─────────────────────────────────────────────────────────┤
│ 标签页: 连接 | 显示 | 音频 | 控制 | 录制 | 窗口 | 高级    │
│ ┌─────────────────────────────────────────────────────┐ │
│ │ (当前标签页的表单控件)                                │ │
│ └─────────────────────────────────────────────────────┘ │
├─────────────────────────────────────────────────────────┤
│ 命令预览: scrcpy -m1920 -b8M --video-codec=h265 ...       │
│ [保存预设]  [启动 ▶]                                       │
└─────────────────────────────────────────────────────────┘
```

- **设备栏**：实时列出已连接设备，支持无线连接与刷新。
- **标签页**：按上面 6 类分组，降低单屏复杂度。
- **命令预览**：随表单变化实时更新，用户可复制/核对，避免"黑箱"。
- **启动**：调用 `scrcpy` 并传入拼装好的参数数组。

---

## 5. 文件结构（建议实现）

```
scrcpy-gui/
├── main.py                 # 入口，创建 QApplication + 主窗口
├── ui/
│   ├── main_window.py      # 主窗口布局（设备栏 + 标签页 + 预览）
│   ├── tabs/
│   │   ├── connection.py
│   │   ├── video.py
│   │   ├── audio.py
│   │   ├── control.py
│   │   ├── recording.py
│   │   └── window.py
│   └── widgets.py          # 复用的开关/下拉/数字输入
├── core/
│   ├── adb.py              # 解析 adb devices、tcpip 连接
│   ├── launcher.py         # 拼装参数 + subprocess 启动 scrcpy
│   └── presets.py          # 预设 JSON 读写
├── presets/                # 用户保存的预设
└── requirements.txt        # PyQt6
```

---

## 6. 实现里程碑

1. **MVP（核心可用）**：设备发现 + 显示/音频/控制基础参数 + 命令预览 + 启动。
2. **录制与窗口**：录制参数、窗口参数、仅录制模式。
3. **预设系统**：保存/加载/删除 JSON 预设，启动时记忆上次配置。
4. **体验增强**：参数合法性校验（如裁剪格式）、启动日志面板、错误提示、多设备并行启动。
5. **打包分发**：PyInstaller 产出单文件 exe，与官方 scrcpy 同目录。

---

## 7. 风险与注意

- **版本差异**：音频转发需 Android 11+，摄像头镜像需 12+；GUI 应根据设备 API 级别禁用不可用项。
- **厂商限制**：小米等需额外开启「USB 调试（安全设置）」才能键鼠控制；GUI 应在失败时给出提示链接。
- **无线连接**：需先 `adb tcpip 5555` 再 `--tcpip=IP`，GUI 应自动化这一步。
- **路径/注入**：启动参数用数组传递，文件名字段需转义，避免 shell 注入。
- **二进制依赖**：若同目录无 `scrcpy`，应引导用户从官方仓库下载，不内嵌。

---

## 8. 下一步

本规划配套一个可交互 HTML 原型（`prototype.html`），可直接在浏览器预览界面与实时命令拼装效果。

确认方向后，我可以：
- (A) 直接用 **PyQt6** 实现可运行的 MVP；或
- (B) 先按原型微调交互细节，再进入实现。
