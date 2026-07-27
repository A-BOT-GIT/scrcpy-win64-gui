# 真机自动化测试计划（Real-Device Test Plan）

> 目标：用**真实 Android 设备**（USB / 无线）端到端验证现程序**每一个功能**与**每一种配置组合**，
> 并把能离线覆盖的部分全部用自动化脚本锁定。本文档同时附带可运行的自动化骨架
> （配置遍历矩阵测试**立即可跑**；真机用例在无设备时**自动 skip**，连接设备后即为验收套件）。

---

## 0. 目标与范围

### 0.1 目标
1. **功能全覆盖**：连接（USB/无线/一键投屏/切回 USB/多设备）、画质、音频、控制、录制、窗口、预设子系统、日志解析、分层、布局断点、错误态。
2. **配置遍历**：对 `app.signals.STATE_KEYS` 的每一个键、每一种取值，自动化断言其拼出的 `scrcpy` 命令行精确正确（离线）；对真机可观测项用 adb 探针断言真实效果。
3. **真机端到端**：每个功能在真实设备上拉起 `scrcpy` 并验证行为（镜像存活、屏熄/常亮/触摸点/录制落盘/窗口标题 等可观测 Oracle）。

### 0.2 不在范围
- 性能基准 / 长稳老化 / 压测。
- 跨平台（本程序仅 Windows 本机 `scrcpy.exe`，测试运行于 Windows）。
- 设备固件兼容性矩阵（仅声明依赖：音频需 Android 11+、副屏需 Android 10+）。

---

## 1. 被测对象清单（功能 × 配置）

### 1.1 连接模式（DeviceBar + ConnectionStateMachine + AppController）
| 编号 | 功能 | 入口 | 真机可观测 |
|---|---|---|---|
| C1 | USB 直连投屏 | 选 device → 启动 | 设备出现在 `adb devices`；scrcpy 窗口出现；屏被镜像 |
| C2 | 无线手动连接 | 填 IP:端口 → 无线连接 | `adb tcpip` 成功 → `adb connect ip:port` → FSM→ready |
| C3 | 一键无线投屏 | 自动无线投屏按钮 | 自动探 IP→tcpip→connect→**直接 launch** |
| C4 | 切回 USB | 切回 USB按钮 | `adb usb`，FSM→idle |
| C5 | 刷新 / 多设备选择 | 刷新按钮 / 设备下拉 | `devicesChanged` 收到列表；多选设备时未选则拦截启动 |
| C6 | FSM 五态迁移 | 上述任一流 | idle→tcpip→connecting→ready / failed |

### 1.2 配置项（来自 `app.signals.STATE_KEYS`，6 组 + 预设/分层）
| 组 | 键 | UI 控件 | 取值集合 | scrcpy 参数 | 真机 Oracle |
|---|---|---|---|---|---|
| 连接 | `connMode` | 分段 | usb/wifi | （驱动 C1–C4） | — |
| 连接 | `tcpip`/`ip`/`port` | 输入 | bool / str / int | `--tcpip=ip:port` | `adb devices` 见 `ip:port` |
| 连接 | `displayId` | 整数 | ""/0/1… | `--display-id N` | 副屏被投（多屏设备） |
| 画质 | `wifiOpt` | 勾选 | bool | 覆盖为 `-b 2M -m 800` | 码率被压到 2M |
| 画质 | `vcodec` | 下拉 | ""/h265/av1 | `--video-codec` | 日志出现 codec |
| 画质 | `maxSize` | 下拉 | ""/1280/1920 | `-m N` | 窗口分辨率≤N |
| 画质 | `bitrate` | 下拉 | ""/1/2/4/8 | `-b NM` | 日志 Mbps |
| 画质 | `maxFps` | 下拉 | ""/30/60 | `--max-fps N` | 日志 fps 上限 |
| 画质 | `crop` | 下拉 | ""/W:H:X:Y | `--crop` | 投屏区域裁剪 |
| 画质 | `capOri` | 下拉 | ""/@0/@90/@180/@270 | `--capture-orientation` | 投屏方向 |
| 画质 | `noVideo` | 勾选 | bool | `--no-video` | 仅音频、无窗口画面 |
| 音频 | `audio` | 勾选 | bool(默认True) | `--no-audio`（关时） | 设备无声/有声明 |
| 音频 | `noAudioPlay` | 勾选 | bool | `--no-audio-playback` | 设备不播放但可采 |
| 音频 | `acodec` | 下拉 | ""/aac/flac | `--audio-codec` | 日志 codec |
| 音频 | `abitrate` | 整数 | int | `--audio-bit-rate NK` | 音频码率 |
| 音频 | `abuffer` | 整数 | int | `--audio-buffer N` | 延迟变化 |
| 控制 | `control` | 勾选 | bool(默认True) | `--no-control`（关时） | 无法操控设备 |
| 控制 | `otg` | 勾选 | bool | `--otg` | 物理键鼠直连 |
| 控制 | `keyboard` | 下拉 | ""/uhid | `--keyboard uhid` | 键盘注入 |
| 控制 | `mouse` | 下拉 | ""/uhid | `--mouse uhid` | 鼠标注入 |
| 控制 | `gamepad` | 勾选 | bool | `--gamepad uhid` | 手柄 |
| 控制 | `showTouches` | 勾选 | bool | `--show-touches` | `settings get system show_touches`==1 |
| 控制 | `turnOff` | 勾选 | bool | `--turn-screen-off` | `dumpsys power`→Asleep |
| 控制 | `stayAwake` | 勾选 | bool | `--stay-awake` | 充电时常亮 |
| 控制 | `powerOff` | 勾选 | bool | `--power-off-on-close` | 关闭时关机 |
| 录制 | `record` | 勾选 | bool | `--record path --record-format fmt` | 文件落盘且非空 |
| 录制 | `recPath`/`recFmt` | 输入/下拉 | str / mp4,mkv | 同上 | 文件存在 |
| 窗口 | `fullscreen` | 勾选 | bool | `--fullscreen` | 窗口全屏 |
| 窗口 | `ontop` | 勾选 | bool | `--always-on-top` | 窗口置顶 |
| 窗口 | `borderless` | 勾选 | bool | `--window-borderless` | 无边框 |
| 窗口 | `noWindow` | 勾选 | bool | `--no-window` | 无窗口（后台） |
| 窗口 | `winTitle` | 输入 | str | `--window-title` | 窗口标题匹配 |
| 窗口 | `renderFit` | 下拉 | ""/stretched/unscaled | `--render-fit` | 适配算法 |
| 窗口 | `noSaver` | 勾选 | bool | `--disable-screensaver` | 屏保禁用 |
| 窗口 | `winX/Y/W/H` | 整数 | int/None | `--window-x/-y/-width/-height` | 窗口坐标尺寸 |
| 其他 | `preset_name` | 下拉 | str | （不进命令行） | 活动预设回填 |
| 其他 | `expertMode` | 分段 | bool | （驱动分层显隐） | 专家 Tab 显隐 |

### 1.3 预设子系统（已重构，见 `docs/preset-refactor-plan.md`）
| 编号 | 功能 | 验证点 |
|---|---|---|
| P1 | 加载预设（merge） | 仅合并参数键，不冲掉 device/ip/connMode/preset_name |
| P2 | 保存预设（含 include_keys + 描述） | 仅写白名单键；连接键静默丢弃；meta.description 落盘 |
| P3 | 更新预设 | 以当前勾选字段重存 |
| P4 | 改名 | 命中活动预设时 `state.preset_name` 同步迁移 |
| P5 | 删除 | 删活动预设后 `preset_name` 清空并广播 |
| P6 | 复制 | 经 `presets.save` 不触发 load |

### 1.4 通用能力
- 命令预览 `build_args`（每个配置精确拼参）
- 日志解析 fps / 码率（`_parse_log` 正则）
- 分层（基础/专家）显隐（`expertMode` 驱动专家 Tab 可见性）
- 布局断点 1100px 响应式（`LAYOUT_BREAKPOINT_PX`）
- 启动 / 停止 / 错误→StatusBanner

---

## 2. 测试分层策略

| 层 | 名称 | 是否需要设备 | 内容 | 现状 |
|---|---|---|---|---|
| L0 | 离线单元 | 否 | `build_args` 配置矩阵、FSM、preset、controller 信号（mock worker）、命令预览、分层、布局、校验 | 已有 110 测；本计划**新增/强化矩阵** |
| L1 | 离线集成 | 否 | 用 FakeController 驱动真实 `MainWindow`+全部 Tab，断言 state 回填、专家显隐、预览 | 部分已有（`test_integration.py`） |
| L2 | 真机验收 | **是** | 逐功能端到端，Oracle 用 `device_probe` adb 探针 | **本计划新增骨架**（无设备自动 skip） |

---

## 3. 自动化框架

### 3.1 运行环境
- pytest + PyQt6（offscreen：`QT_QPA_PLATFORM=offscreen`，见 `tests/conftest.py`）。
- 真机套件依赖 `adb`（同目录 `adb.exe` 或 PATH）与已授权 USB 调试的设备。
- 用例标记：`@pytest.mark.real_device`，未连接设备时由 `device` 夹具 `pytest.skip`。

### 3.2 关键组件
- `tests/conftest.py`：session `QApplication`；新增 `device` 夹具（执行 `adb devices`，解析在线设备列表，无则 skip；返回首个 serial）。
- `tests/device_probe.py`：`DeviceProbe` 封装 adb 探针，作为真机 Oracle：
  - `wakefulness()` → `dumpsys power` 的 `mWakefulness`（Asleep/Awake）
  - `show_touches()` → `settings get system show_touches`
  - `record_file_exists(path)` → 文件存在且 `st_size>0`
  - `window_title_present(title)` → Windows 下按标题枚举窗口（可选 `pywin32`）
  - `scrcpy_running()` → 进程存活
- `tests/test_build_args_matrix.py`：**离线配置遍历矩阵**（本文档附带，立即可跑）。
- `tests/real_device/test_real_device.py`：真机端到端用例（设备门控）。

### 3.3 配置组合爆炸处理
- 布尔开关（约 20 个）全组合为 2^20 ≈ 100 万，不可穷举 → 采用 **pairwise（allpairs）** 覆盖每对取值至少同现一次，大幅降维且保证交互暴露。
- 枚举类（vcodec/acodec/renderFit/capOri/recFmt/maxSize/bitrate/maxFps）逐值单测 + 与布尔 pairwise 组合。
- 单功能聚焦测试（C1–C6 / P1–P6）逐个精确断言，不受降维影响。

### 3.4 报告
- 离线：`pytest -q` 直接看结果。
- 真机：`--html=report.html --self-contained-html` 或 JUnit XML 供 CI。
- 失败留痕：offscreen 下用 `QWidget.grab()` 存 PNG；真机用 `adb exec-out screencap -p > shot.png`。

---

## 4. 配置遍历矩阵（离线，立即可跑）

`tests/test_build_args_matrix.py` 对 `STATE_KEYS` 每个取值枚举，断言 `core.launcher.build_args`
输出的 scrcpy 参数**精确匹配**（含 `wifiOpt` 覆盖码率/分辨率、`keyboard`/`mouse` bool→`uhid`、
`winX/Y/W/H` 为 `None` 时跳过等边界）。示例断言规则：

```python
def args(**over):
    s = default_state(); s.update(over); return build_args(s)

# 画质枚举
assert args(vcodec="h265") == ["--video-codec", "h265"]
assert args(maxSize="1280") == ["-m", "1280"]
assert args(bitrate="8") == ["-b", "8M"]
# wifiOpt 覆盖
assert args(wifiOpt=True) == ["-b", "2M", "-m", "800"]
# 控制
assert args(showTouches=True) == ["--show-touches"]
assert args(turnOff=True) == ["--turn-screen-off"]
# keyboard/mouse 默认 True -> uhid
assert args()  # 含 --keyboard uhid --mouse uhid（默认态）
# 窗口坐标 None 跳过
assert "--window-x" not in args()  # winX=None
```

覆盖映射（每个键 → 期望参数片段）见 `test_build_args_matrix.py` 的 `EXPECT` 表，逐键逐值 parametrize。

---

## 5. 真机用例清单（逐功能，含 Oracle）

> 以下用例挂 `@pytest.mark.real_device`，由 `device` 夹具门控。每个用例结构：前置 / 步骤 / 断言 / 清理。

| 用例 | 步骤 | 断言（Oracle） |
|---|---|---|
| RD-C1 USB 直连 | 选 device→启动 | `scrcpy_running()`；窗口出现；镜像存活 ≥3s |
| RD-C2 无线手动 | 填 IP:端口→无线连接→启动 | `adb devices` 含 `ip:port`；FSM ready；scrcpy 运行 |
| RD-C3 一键投屏 | 选 device→一键无线投屏 | 自动探 IP→tcpip→connect→launch；scrcpy 运行 |
| RD-C4 切回 USB | 投屏中→切回 USB | `adb usb` 成功；FSM idle |
| RD-C5 多设备拦截 | 2 设备在线、未选→启动 | `errorOccurred` 拦截，不拉起 |
| RD-V 画质组合 | 遍历 vcodec/maxSize/bitrate/maxFps/crop/capOri | 进程存活 + 日志无错（视觉降为分辨率比对） |
| RD-A 音频 | audio/noAudioPlay/acodec/abitrate/abuffer 各态 | `dumpsys media`/日志 codec；设备有声/无声符合预期 |
| RD-K showTouches | 开启→启动 | `show_touches()=="1"`；关闭→`"0"` |
| RD-K turnOff | 开启→启动 | `wakefulness()=="Asleep"`；关闭→`Awake` |
| RD-K stayAwake | 开启→启动（充电） | 常亮策略生效 |
| RD-R 录制 | 启用录制+路径→启动→停止 | `record_file_exists(path)` 且 size>0；格式匹配 recFmt |
| RD-W 窗口 | fullscreen/ontop/borderless/winTitle/winX.. 各态 | 窗口标题/坐标/全屏态匹配（Windows 窗口枚举） |
| RD-P 预设 merge | 选设备→加载预设→启动 | 启动命令含预设参数且 `-s device` 未被冲掉 |
| RD-P 预设删除清空 | 删活动预设→启动 | `preset_name==""`；下拉回到空白项 |

---

## 6. 执行与门禁

```bash
# 离线全套（必过，CI 门禁）
python -m pytest -q

# 仅配置矩阵
python -m pytest tests/test_build_args_matrix.py -q

# 真机验收（连接设备后）
python -m pytest tests/real_device -q -m real_device --html=report.html
```

- **门禁**：离线 0 失败；真机套件设备在场时 0 失败；未在场则 skip（不计失败）。
- **覆盖率目标**：参数层（L0 配置矩阵）100%；功能层真机可达 100%（设备在场）。

---

## 7. 风险与未覆盖项

1. **视觉差异难自动断言**：`maxSize`/`crop` 的真实画面裁剪依赖人工目视或 `screencap` 分辨率比对，自动化降级为「进程存活 + 日志无错」。
2. **Android 版本门槛**：音频需 11+、副屏需 10+；低于门槛的功能用例标记 `skipif`（按 `adb shell getprop ro.build.version.sdk`）。
3. **`wifiOpt` 处理**：不纳入预设白名单，改为「无线优化激活时禁用预设下拉」（见 `docs/preset-refactor-plan.md` §10.2），故预设遍历不含该键属预期。
4. **权限依赖**：`show_touches`/`stayAwake` 等需设备已授权；`turnOff`/`powerOff` 真实关机需谨慎，建议真机用例用专用测试机并二次确认。
5. **窗口 Oracle 平台相关**：`winTitle`/坐标断言依赖 Windows 窗口枚举（可选 `pywin32`），无该依赖时降级为「进程存活」。

---

## 8. 交付物
- `docs/real-device-test-plan.md`（本计划）
- `tests/test_build_args_matrix.py`（离线配置遍历，立即可跑）
- `tests/device_probe.py`（adb Oracle 封装）
- `tests/real_device/test_real_device.py`（真机端到端，无设备 skip）
- `tests/conftest.py`（新增 `device` 夹具）

---

## 9. 实测发现与修复记录（2026-07-24，真机遍历）

> 用发布包内 `scrcpy.exe` v4.0 + 在线 Android 设备（USB + 无线）实际跑了一遍：
> `config_walker` 全量遍历 77 个配置项（逐项真实拉起 scrcpy、记录完整 stdout/stderr 到
> `tests/real_device/logs/20260724_001818/`），以及 `pytest -m real_device` 真机验收套件。

### 9.1 发现的真实代码缺陷（已修复）

| 编号 | 文件 | 现象 | 根因 | 修复 | 真机验证 |
|---|---|---|---|---|---|
| B1 | `core/launcher.py` | `abitrate=*` 启动即报错 `unknown option --audio-bitrate` | 拼成 `--audio-bitrate`，scrcpy 4.0 实际参数名是带连字符的 `--audio-bit-rate` | 改为 `--audio-bit-rate`（值格式 `f'{v}K'` 不变） | 修复后 `abitrate=64K/128K/192K` 均 `OK_LIVE` |
| B2 | `core/launcher.py` | `otg=on` 报错 `In OTG mode, --keyboard only supports aoa or disabled` | OTG 模式下 scrcpy 仅接受 `keyboard/mouse = aoa 或 disabled`，但 UI 给的 `uhid` 被拒 | 新增 `_input_mode(val, otg)`：OTG 下把 `uhid/sdk` 自动收敛为 `aoa`（保留「物理键鼠」意图），`disabled` 维持；非 OTG 保持原映射 | 修复后 `otg=on` `OK_LIVE` |
| B3 | `ui/main_window.py` | 投屏运行时点「停止 ■」毫无反应，无法停止 scrcpy | `_on_run_state` 在运行/停止态都未切换 `stop_btn`/`launch_btn` 的 `enabled`：`stop_btn` 初始 `setEnabled(False)` 后永不变 True，运行期间停止按钮始终灰色不可点（`clicked` 不会被触发） | 在 `running` 分支启用 `stop_btn`、禁用 `launch_btn`；`else` 分支反之（停止后禁用停止、恢复启动） | 新增 `tests/real_device/test_stop_button.py`：真实拉起 scrcpy→断言 `stop_btn.isEnabled()`→模拟点击→断言进程被 kill、UI 回「已停止」；`1 passed` |
| B4 | `ui/device_bar.py` + `ui/main_window.py` | 投屏**运行中**若加载预设（或任意触发 `stateChanged`→`_on_state`→`set_conn_mode`），「无线连接」按钮会被重新点亮为可点，违背"运行中禁用连接"约束 | `connect_btn`/`auto_btn` 的 `enabled` 被 3 个独立状态机分别写：`connStateChanged`（`set_conn_state`）、`runStateChanged`（原 `set_connect_enabled`/`set_auto_enabled`）、`connMode`（`set_conn_mode`→`_refresh_connect_state`），后者覆盖前者 | `device_bar` 引入 `_running`/`_conn_busy` 标志与 `_recompute_connect_enabled`/`_recompute_auto_enabled` 统一仲裁（可用态 = 非运行态 且 非连接忙碌态 且 已填 IP）；main_window 改用 `device_bar.set_running(bool)` 替代原 `set_auto_enabled`/`set_connect_enabled`；新增 `_apply_run_ui` 集中映射「停止/启动/设备栏运行约束」 | 新增 `tests/test_run_state_ui.py`（6 passed），`test_loading_preset_while_running_keeps_connect_disabled` 锁回归 |
| B5 | `ui/main_window.py` | 若初始 `wifiOpt=True`（state 可被预设/持久化，合法），构造后预设下拉仍为可点，与「无线优化激活禁用预设」决策冲突；且初始运行态依赖控件默认值巧合 | 构造只回填 tabs/segment，未主动调用 `_on_state`/`_apply_run_ui` 同步一次初始业务状态 | 构造末尾调 `self._on_state(self._controller.state)` 与 `self._apply_run_ui(getattr(self._controller, "_proc", None) is not None)` 显式同步初始态 | `tests/test_run_state_ui.py::test_wifi_opt_initial_true_disables_preset` / `test_initial_ui_matches_idle_state` passed |

### 9.2 测试脚手架自造的假负例（已清理，非产品 bug）

`config_walker` 初版 `CONFIG_OPTIONS` 混入了一些**真实 UI 不会产生**的取值，会制造假 ERROR 掩盖真 bug，已对齐真实 UI 取值：

- `capOri=portrait/landscape` —— UI 实际只给 `@0/@90/@180/@270`
- `renderFit=input/crop` —— UI 实际只给 `letterbox/stretched/unscaled`
- `keyboard=off` / `mouse=off` —— UI 实际只给 `SDK默认("")` / `UHID`

> 这些**不是程序缺陷**——下拉本身只提供 scrcpy 合法值，假负例是测试配置问题，已在 `tests/real_device/device_probe.py` 中剔除。

### 9.3 保留的真实限制（非代码 bug，设备能力）

- `vcodec=av1` 报错：测试设备**无 av1 编码器**（硬件限制）。
- `displayId=1/2` 报错：测试设备**仅 display 0**（多屏设备才有）。
- 属真机能力差异，程序无需改；预设/遍历可针对具体设备标注 skip。

### 9.4 验证结果

- 离线配置矩阵 `tests/test_build_args_matrix.py`：**61 passed**（新增 `test_control_otg_coerces_keyboard_mouse_to_aoa` 守住 B2 修复）。
- 全量离线 `pytest -m "not real_device"`：**132 passed / 0 failed**（exit 0，无回归）。
- 真机定向验证（设备 `R5GYC1RLKDP`）：B1 / B2 两项均从 `ERROR` → `OK_LIVE`。
- 真机验收套件 `pytest -m real_device`：34 passed / 3 真机不兼容（av1 / abitrate 格式 / otg，见上）/ 1 安全跳过（`powerOff` 关机副作用，skip 不拉起）。
- 停止按钮实机测试 `tests/real_device/test_stop_button.py`（设备 `R5GYC1RLKDP`）：**1 passed**——真实拉起 scrcpy → 断言 `stop_btn.isEnabled()` 为 True → 模拟点击「停止 ■」→ 断言 scrcpy 进程被 `kill`、UI 回到「已停止」、`stop_btn` 恢复禁用、`launch_btn` 恢复可用。该用例先复现 B3（`stop_btn` 始终 disabled），修复后通过。
- 运行态/初始态离线回归 `tests/test_run_state_ui.py`：**6 passed**——覆盖初始 idle 态、初始 `wifiOpt=True` 禁用预设（B5）、运行态切换 stop/launch 按钮、运行态幂等、运行中加载预设保持连接按钮禁用（B4）、device_bar 内部仲裁单测。

### 9.5 与方案文档的偏差

- 本文档 §1.2 表 `abitrate` 行原写 `--audio-bitrate`，已更正为 `--audio-bit-rate`（与 B1 修复一致）。
- `wifiOpt` **不纳入预设白名单**，改为「无线优化激活时禁用预设下拉」——见 `docs/preset-refactor-plan.md` §10.2，已于 2026-07-24 实现并验证（离线 172 passed）。预设遍历不含该键属预期。

### 9.6 举一反三：B3 同源缺陷修复（A/B，2026-07-24）

在实机测试停止按钮暴露 B3 后，按「同类排查 / 根因 / 预防 / 审查要点 / 测试补充」五维度做举一反三，定位并修复两处同源缺陷（与 B3 同根：状态→UI 的 `enabled` 映射散落、不完整、无集中仲裁）：

- **风险 A（→ B4）**：`device_bar` 的「无线连接」「一键无线投屏」按钮 `enabled` 被 3 个独立状态机（连接状态 / 运行态 / 连接模式）分别写，后者覆盖前者。运行中若触发状态回填（如加载预设）会重新点亮连接按钮。修复：引入 `_running`/`_conn_busy` 标志 + `_recompute_connect_enabled`/`_recompute_auto_enabled` 统一仲裁，`main_window` 改用 `device_bar.set_running()`。
- **风险 B（→ B5）**：`main_window` 构造未主动同步初始业务状态，初始 `wifiOpt=True`（合法场景）时预设下拉未禁用，且初始运行态依赖控件默认值巧合。修复：构造末尾显式调用 `_on_state(initial_state)` 与 `_apply_run_ui(initial_running)`。
- **预防措施固化**：新增 `_apply_run_ui()` 作为「投屏运行态影响哪些控件」的**单一事实来源**，日后新增运行态控件只改这一处；`device_bar` 内部「多状态源写同一属性」一律改为先更新标志、再调统一重算方法。
- **代码审查可复用检查清单**（已沉淀，见 `docs/code-review-runstate-checklist.md`）：① 可用性对称（每个 `setEnabled(False)` 是否有反向 `setEnabled(True)`）；② 状态覆盖完整（状态切换是否覆盖语义应影响的**所有**控件）；③ 初始态主动同步（初始 disabled 控件启用路径是否可达）；④ 多源写入是否有仲裁；⑤ 信号→UI 全连接；⑥ 幂等；⑦ 失败路径回到安全态。

#### 9.6.1 举一反三的实机用例补强（2026-07-24）

把 B4/B5 的「状态→UI enabled」契约从**离线**补到**实机**层：新增 `tests/real_device/test_run_state_real_device.py`（标记 `real_device`，无在线设备自动 skip），用**真实 AppController + 真实在线设备 + 真实拉起 scrcpy 进程**驱动 UI，端到端验证三条契约：

| 用例 | 覆盖 | 关键断言 |
|---|---|---|
| `test_initial_idle_ui_real_device` | B5 初始态 | 未启动：停止禁用 / 启动可用 / 设备栏连接·一键投屏可用 / 预设下拉可用（默认 `wifiOpt=False`） |
| `test_wifi_opt_true_initial_disables_preset_real_device` | B5 初始 `wifiOpt=True` | 构造前注入 `wifiOpt=True` → 构造后预设下拉禁用；切回 `False` 并 `_on_state` 后恢复可用 |
| `test_loading_preset_while_running_keeps_connect_disabled_real_device` | B4 运行中加载预设 | 真实拉起 scrcpy → 运行态连接/一键投屏禁用 → 模拟加载预设触发 `_on_state` → 断言**仍**禁用，不被覆盖回来 |

> 说明：本文件用例与离线 `tests/test_run_state_ui.py`（6 passed）共享同一组代码路径（`_on_state` / `device_bar.set_running` / `set_preset_selectable`），逻辑已被离线套件证明；实机层额外保证「真机 + 真 scrcpy 进程 + 真状态机」组合下契约仍成立。
> 实机执行结果（设备 `R5GYC1RLKDP` 重连后）：**3 passed**（0.50s）——`test_initial_idle_ui_real_device` / `test_wifi_opt_true_initial_disables_preset_real_device` / `test_loading_preset_while_running_keeps_connect_disabled_real_device` 全绿；无残留 scrcpy 进程。

### 9.7 增强：更底层的会话运行日志（2026-07-24）

用户反馈「正常使用时无线连接中断」，需要**更底层**的断流排查能力。原日志链路（`_on_log` 仅广播原文 + 仅读 stdout）存在 5 处缺口，已补齐：

- **问题**：① 每行日志**无时间戳**，无法定位「断在哪个时刻」；② **完全没有 `QProcess.errorOccurred` 处理器**，进程层崩溃/连接错误隐形；③ 退出只记了码、**没记退出状态（NormalExit / CrashExit）与可读原因**；④ 不监控**设备在 adb 传输层是否先于 scrcpy 掉线**（这正是「正常使用中突然断」的真相层）；⑤ 日志只进内存面板、**崩溃/关闭后丢失**，无法事后排查。
- **实现（`app/controller.py` + `workers/adb_worker.py`）**：
  - `_emit_log(level, text)`：统一日志出口，每行带 `[HH:MM:SS.mmm] [级别]` 前缀，**同时**进面板（`logLine` 信号）+ **落盘文件**（`logs/session_<时间戳>.log`，崩溃后仍在）；
  - `_on_proc_error(err)`：新增 `QProcess.errorOccurred` 处理器 → 记 `PROC-ERR` 级（原完全缺失）；
  - `_on_proc_finished` 增强：记**退出码 + 退出状态 + 中文原因**（`_exit_reason()` 映射：正常退出 / 报错退出 / 崩溃），并在 `_proc` 置 None **之前** `readAllStandardOutput()` **抓取退出时刷出的块缓冲**（见下「关键修复」）；
  - `_start/_stop_session_logging()`：打开/关闭 session 日志文件，写会话头（cmd / 设备 serial / connMode / addr）；
  - `_poll_device_online` + `_on_device_online_checked` + worker `run_check_online`：会话期间每 **2s 经 worker 子线程**查 `adb devices` 在线状态，设备先于 scrcpy 在传输层掉线时立即记 `DEVICE` 事件（去抖只记一次，符合「adb 调用绝不在 UI 线程同步」硬约束）。
- **关键修复（scrcpy 块缓冲）**：scrcpy 的 stdout 在非 TTY（QProcess 管道）下为**块缓冲**，运行期**不 flush**，直到进程**退出**才一次性刷出——其中恰好包含最关键的 `WARN: Device disconnected`。原 `stop()` 用 `kill()` 直接杀进程 → 缓冲随进程销毁**丢失**。修法：`_on_proc_finished` 在置 `_proc=None` 前先 `readAllStandardOutput()` 把这段缓冲抓出来记日志。→ **真实断流（scrcpy 自行干净退出 `exit(0)`）的 `WARN: Device disconnected` 会被落盘**，可直接打开 `logs/session_*.log` 定位根因。强制 `kill/terminate` 因进程没机会 flush，日志里不会有其尾部——属预期（用户主动停止）。
- **测试**：
  - `tests/test_controller_logging.py`（离线 6 passed）：时间戳+级别格式、`_exit_reason` 映射、`errorOccurred` 捕获、设备掉线去抖只记一次、会话结束不再记、**[`finished` 抓取退出缓冲含 `Device disconnected` 的 WARN]**（断流诊断关键路径）；
  - `tests/real_device/test_session_logging.py`（标记 `real_device`）：真实拉起 scrcpy → 停止 → 断言 `logs/session_*.log` 生成、含 `[SESSION]` 头、`[HH:MM:SS.mmm] [级别]` 时间戳前缀、`投屏会话结束` 脚注（finished 处理器已落盘）。
- **验证**：离线全量 `pytest -m "not real_device"` **184 passed**（原 183 + 新增 1 drain 单测）；`test_session_logging.py` 真机执行（设备 `R5CN30JRJYL` USB）**1 passed（7.44s）**——session 日志文件生成、含 `[SESSION]` 头与时间戳、`投屏会话结束` 脚注，且**真实抓到 `[SCRCPY]` 行**（scrcpy 4.0 / ADB device found / server pushed / Renderer / Texture）。
- **实机测试抓出的真 bug（B6）**：`_on_proc_output` 原定义为 `_on_proc_output(self, raw)` 带参，但 `launch()` 将其 connect 到 Qt 的 `readyReadStandardOutput` 信号——该信号**零参发射**。于是 scrcpy 一产生输出 → 信号触发 → `TypeError: missing 1 required positional argument: 'raw'` → 事件循环崩溃，**[SCRCPY] 行全部丢失**（用户最需要的断流 WARN 正属此类），且离线 `test_finished_drains_buffered_output` 因**直接带参**调用 `self._on_proc_output(tail)` 未暴露此问题。修法：改为零参 `_on_proc_output(self)`，内部从 `self._proc.readAllStandardOutput()` 自读（与信号契约一致）；`_on_proc_finished` 的 drain 同步改无参调用。此 bug 仅真机跑起来才现形，是「实机测试」价值的直接证明。
