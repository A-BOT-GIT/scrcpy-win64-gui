> 来源：架构师 高见远（software-architect）界面重构架构设计方案。
> 基线：PRD 实证结论 + 主理人 9 项决策（薄视图 + 轻量 controller / MVP 风格 + 沿用 core/；候选 B 左右分栏为主；命令预览右侧常驻；预设底部下拉+管理弹窗；无线连接状态机最小可行；基础/专家分层首屏基础；保留无边框标题栏；窗口≥1100px；P2-2/3/4 留后续）。
> 汇编：主理人 齐活林（Delivery Director）。生成于 2026-07-22。
> 性质：纯设计文档，**未创建/编辑任何源文件**，仅基于现有代码实证给出重构蓝图。
> 决策更新：原第 8 节 10 项待确认已于 2026-07-23 由用户拍板（见第 8 节 ✅ 标注），本文件已据决议同步更新（窄屏断点/基础层范围/预设路径/wifiOpt 提示形态/错误横幅/信号携带 serial/测试基线等）。

# scrcpy-gui 界面重构 · 架构设计方案

---

## 1. 实现方案 + 框架选型

### 1.1 总体分层（MVP 风格，视图/逻辑解耦）
- **视图层（ui/）**：`MainWindow` 仅做"壳"——布局 + 渲染 + 事件转发，经信号/槽与 controller 通信；自身不出现 `subprocess`/`QProcess`/`adb.*` 直接调用（满足 P0-2）。
- **逻辑层（app/，新建）**：`AppController`（QObject，充当 MVP 的 Presenter）持有 `state` 字典、持有并编排 `AdbWorker`、管理 `QProcess` 生命周期、解析 scrcpy 日志、驱动 `ConnectionStateMachine`。视图调用其 public slot 方法，controller 通过信号把结果回传视图。
- **工具层（core/，沿用）**：`adb.py`（同步函数，由 worker 线程调用，不阻塞主线程）、`launcher.py`（`build_args` / `launch_qprocess`）、`presets.py`（重构为 `PresetManager`，增删改查）。
- **异步层（workers/，新建）**：`AdbWorker`（QObject + QThread）把阻塞的 adb 调用搬到子线程，结果经信号回主线程。

### 1.2 controller 层机制（信号/槽）
- `MainWindow`（及 tabs/widgets）构造时注入 `AppController` 引用。
- 用户操作 → 视图调用 controller 的 slot（`set_value / launch / connect_wireless / refresh_devices / load_preset ...`）。
- controller 内部更新 state、编排 adb（经 worker）、管 QProcess、解析日志，再发射信号（`commandChanged / logLine / connStateChanged / runStateChanged / devicesChanged / errorOccurred / stateChanged / statusMessage`）。
- 视图 `connect` 这些信号到自己的更新槽（更新控件/面板/横幅）。
- 这是经典 MVP：View 调 Presenter 方法，Presenter 发信号回 View，双向解耦、可单测。

### 1.3 异步方案：推荐 QThread + QObject Worker（不引入 qasync）
| 候选 | 结论 | 理由 |
|---|---|---|
| **QThread + QObject Worker** | ✅ 采用 | ① adb 调用本质是 `subprocess.run` 阻塞 I/O，非 native async，QThread 最自然，无需改造 core；② 零新增运行时依赖；③ PyQt6 原生 `QThread` 与信号/槽无缝，worker 结果经信号回主线程，契合"长操作走 worker，结果经信号回主线程"约定；④ 团队已熟悉 PyQt6，维护/调试简单。 |
| asyncio + qasync | ❌ 不采用 | 需把 `app.exec()` 换成 asyncio 事件循环，与 PyQt 原生循环有摩擦；本项目无 native async 资源可 `await`，收益低、复杂度高。 |

> 实现要点：`AdbWorker` 用 `moveToThread` 模式；`AppController` 持有 worker 与 `QThread`，`start()` 后禁用相关按钮，worker `finished/error` 信号回主线程后 `controller` 更新状态并发信号。

### 1.4 连接状态机：推荐自管理枚举状态机（不采用 QStateMachine）
| 候选 | 结论 | 理由 |
|---|---|---|
| **自管理枚举状态机**（ConnState enum + `ConnectionStateMachine` QObject） | ✅ 采用 | ① 状态有限（idle→tcpip中→connect中→已就绪/失败，共5态），枚举 + 方法最直观、可读、可单测；② 迁移由 worker 异步结果驱动（tcpip 完成→connecting，connect 完成→ready），枚举状态机在 controller 内直接驱动最顺，无需 `QStateMachine` 的 transition/event 机制；③ 纯 QObject，与 GUI 解耦，仅发 `connStateChanged` 信号，逻辑层不依赖 GUI 绑定。 |
| Qt `QStateMachine` | ❌ 不采用 | 适合带动画/属性过渡的 GUI 场景；此处无过渡需求，反而增加事件驱动复杂度。 |

---

## 2. 文件列表及相对路径（重构后完整结构）

相对路径以 `scrcpy-gui/` 为根。标注：【新建】/【大改】/【小改】/【保留】。

```
scrcpy-gui/
├── main.py                      【小改】创建 AppController 并注入 MainWindow（原仅建 MainWindow）
├── requirements.txt             【新建】PyQt6>=6.6.0 + 开发依赖(pytest)
├── app/
│   ├── __init__.py              【新建】包标识
│   ├── controller.py            【新建】AppController：逻辑层核心(MVP Presenter)
│   ├── connection_fsm.py        【新建】ConnectionStateMachine：枚举状态机(idle/tcpip/connecting/ready/failed)
│   └── signals.py               【新建】集中定义信号类 + 枚举常量(state键名/连接态名)，避免散落
├── workers/
│   ├── __init__.py              【新建】包标识
│   └── adb_worker.py            【新建】AdbWorker：QThread 异步封装 adb.list_devices/tcpip/connect/usb
├── ui/
│   ├── __init__.py              【保留】
│   ├── main_window.py           【大改】薄视图壳（≤250 行）：左右分栏 + 基础/专家切换 + 底部操作栏
│   ├── theme.py                 【保留】扩展少量 token（专家层/横幅/校验色），仍是唯一颜色来源
│   ├── widgets.py               【新建】复用组件工厂(_check/_combo/_line/_int/_group) + LogHighlighter + TitleBar
│   ├── device_bar.py            【新建】设备栏：只读下拉 + 芯片式设备项 + 刷新 + 未填IP禁用连接(P1-4)
│   ├── command_panel.py         【新建】命令预览面板：常驻右侧、实时拼装、复制按钮
│   ├── log_panel.py             【新建】实时日志面板：级别着色 + 封顶1000行 + 清空
│   ├── status_banner.py         【新建】顶部红条错误横幅：≥3s 可见 + 查看日志入口(P1-3)
│   ├── preset_panel.py          【新建】预设下拉[▾] + 管理弹窗(增删改查)(P1-2)
│   └── tabs/
│       ├── __init__.py          【新建】
│       ├── base_tab.py          【新建】BaseTab：字段注册契约 + apply_state 回填 + valueChanged(key,val) 信号
│       ├── connection_tab.py     【新建】连接（基础层）
│       ├── video_tab.py          【新建】显示/画质（基础层）
│       ├── record_tab.py         【新建】录制（基础层开关）
│       ├── audio_tab.py          【新建】音频（专家层）
│       ├── control_tab.py        【新建】控制（专家层）
│       └── window_tab.py         【新建】窗口（专家层）
└── core/
    ├── __init__.py              【保留】
    ├── adb.py                   【保留】同步函数(list_devices/tcpip/connect/usb)，由 AdbWorker 调用，不阻塞主线程
    ├── launcher.py              【保留】build_args(state) 纯函数 + launch_qprocess(args) 返回 QProcess
    └── presets.py               【小改】重构为 PresetManager 类：save/load/list + 新增 rename/delete（保留向后兼容函数）
```

> 说明：`core/adb.py` **不改为异步**——保持同步 `subprocess.run(timeout=20)`，全部由 `AdbWorker` 在子线程调用，从而"保留20s超时"且"不再阻塞UI"（满足 P0-3）。`launcher.launch_qprocess` 仍由 controller 调用（QProcess 对象归 controller 所有，视图只收信号）。

---

## 3. 数据结构和接口（类图）

```mermaid
classDiagram
    direction TB

    class AppController {
        <<QObject>>
        +dict state
        +ConnectionStateMachine fsm
        +AdbWorker worker
        +PresetManager presets
        +signal commandChanged(str)
        +signal logLine(str)
        +signal connStateChanged(serial, state, msg)
        +signal runStateChanged(bool, str, str)
        +signal devicesChanged(list, str)
        +signal errorOccurred(str, str)
        +signal stateChanged(dict)
        +signal statusMessage(str)
        +set_value(key, value)
        +refresh_devices()
        +connect_wireless()
        +back_to_usb()
        +launch()
        +stop()
        +load_preset(name)
        +save_preset(name)
        +rename_preset(old, new)
        +delete_preset(name)
        -_on_log(line)
        -_parse_log(line)
    }

    class ConnectionStateMachine {
        <<QObject>>
        <<enum ConnState: IDLE/TCPIP/CONNECTING/READY/FAILED>>
        +ConnState current
        +signal stateChanged(str, str)
        +to_tcpip()
        +to_connecting()
        +to_ready()
        +to_failed(msg)
        +reset()
    }

    class AdbWorker {
        <<QObject, runs in QThread>>
        +signal finished(tuple)
        +signal error(str)
        +run_list_devices()
        +run_tcpip(port)
        +run_connect(ip, port)
        +run_usb()
    }

    class PresetManager {
        <<core.presets>>
        +save(name, state)
        +load(name) state
        +list() list~str~
        +rename(old, new)
        +delete(name)
    }

    class MainWindow {
        <<QMainWindow, 薄视图壳>>
        -AppController ctrl
        -DeviceBar device_bar
        -CommandPanel cmd_panel
        -LogPanel log_panel
        -StatusBanner banner
        -PresetPanel preset_panel
        -list~BaseTab~ tabs
        +__init__(ctrl)
        +_build_layout()
        +_wire_signals()
        +on_state_changed(state)
        +on_command_changed(cmd)
        +on_log_line(line)
        +on_conn_state_changed(serial, s, msg)
        +on_run_state_changed(running, fps, br)
        +on_devices_changed(devices, err)
        +on_error(title, detail)
    }

    class BaseTab {
        <<QWidget>>
        #dict _fields
        +signal valueChanged(key, value)
        +register(key, widget)
        +apply_state(state)
        +collect_state() dict
    }
    class ConnectionTab
    class VideoTab
    class RecordTab
    class AudioTab
    class ControlTab
    class WindowTab

    class DeviceBar {
        <<QWidget>>
        +signal connectClicked()
        +signal deviceSelected(str)
        +signal refreshClicked()
        +set_devices(list)
        +set_conn_state(s, msg)
        +set_connect_enabled(bool)
    }
    class CommandPanel {
        <<QWidget>>
        +set_command(str)
        +copy()
    }
    class LogPanel {
        <<QWidget>>
        +append_line(str)
        +clear()
    }
    class StatusBanner {
        <<QWidget>>
        +show_error(title, detail)
        +hide()
    }
    class PresetPanel {
        <<QWidget>>
        +signal presetChosen(name)
        +signal manageRequested()
        +set_presets(list)
    }
    class WidgetFactory {
        <<ui.widgets, static>>
        +make_check(text, key) QCheckBox
        +make_combo(label, key, opts) tuple
        +make_line(label, key) tuple
        +make_int(label, key) tuple
        +make_group(parent, title) QVBoxLayout
    }
    class LogHighlighter
    class TitleBar

    MainWindow --> AppController : ctrl (注入)
    MainWindow *-- DeviceBar
    MainWindow *-- CommandPanel
    MainWindow *-- LogPanel
    MainWindow *-- StatusBanner
    MainWindow *-- PresetPanel
    MainWindow *-- BaseTab
    BaseTab <|-- ConnectionTab
    BaseTab <|-- VideoTab
    BaseTab <|-- RecordTab
    BaseTab <|-- AudioTab
    BaseTab <|-- ControlTab
    BaseTab <|-- WindowTab
    AppController *-- ConnectionStateMachine
    AppController *-- AdbWorker
    AppController --> PresetManager : 使用
    AdbWorker ..> AppController : finished/error 信号
    ConnectionStateMachine ..> AppController : stateChanged 信号
    AppController ..> MainWindow : 发射信号回视图
    MainWindow ..> AppController : 调用 slots
    WidgetFactory ..> BaseTab : 构建控件并 register
    LogPanel *-- LogHighlighter
    MainWindow *-- TitleBar
```

**通信接口约定（视图 ↔ controller）**
- 视图 → controller：调用 `AppController` 的 public 方法（slots）。Tab 内控件变化 → `BaseTab.valueChanged(key, value)` → `MainWindow` 转发 `ctrl.set_value(key, value)`。
- controller → 视图：发射上述 8 个信号，`MainWindow._wire_signals()` 中 `connect` 到对应 `on_*` 槽；各子面板（DeviceBar/CommandPanel/LogPanel/StatusBanner/PresetPanel）由 MainWindow 在槽里统一驱动。

---

## 4. 程序调用流程（时序图）

### ① 启动 scrcpy（视图→controller→launcher→QProcess→日志回传→视图）
```mermaid
sequenceDiagram
    participant V as MainWindow/视图
    participant C as AppController
    participant L as launcher
    participant P as QProcess
    participant B as LogPanel/StatusBar

    V->>C: launch()
    C->>L: build_args(state)
    L-->>C: args[]
    C->>L: launch_qprocess(args)
    L->>P: start(scrcpy, args)
    C-->>V: runStateChanged(true,"","")
    V->>B: 绿点亮 + 状态"运行中"
    loop 实时输出
        P-->>C: readyReadStandardOutput
        C->>C: _on_log(line) → _parse_log(line)
        C-->>V: logLine(line)
        C-->>V: runStateChanged(true, fps, br)
        V->>B: append_line / 更新 fps·Mbps
    end
    P-->>C: finished(code)
    C-->>V: runStateChanged(false,"","")
    V->>B: 绿点灭 + "已停止"
```

### ② 无线连接状态机流程（视图点击→controller 异步 adb.tcpip→connect→状态更新→视图）
```mermaid
sequenceDiagram
    participant V as DeviceBar/视图
    participant C as AppController
    participant F as ConnectionStateMachine
    participant W as AdbWorker(线程)

    V->>C: connect_wireless()
    C->>F: to_tcpip()
    F-->>C: stateChanged("tcpip","正在 adb tcpip 5555")
    C-->>V: connStateChanged(serial, "tcpip", msg) + 禁用连接按钮
    C->>W: run_tcpip(port)
    W-->>C: finished(code, out, err)
    alt tcpip 成功
        C->>F: to_connecting()
        F-->>C: stateChanged("connecting","正在 adb connect IP:PORT")
        C-->>V: connStateChanged(serial, "connecting", msg)
        C->>W: run_connect(ip, port)
        W-->>C: finished(code, out, err)
        alt connect 成功
            C->>F: to_ready()
            F-->>C: stateChanged("ready","已就绪，可拔线启动")
            C-->>V: connStateChanged(serial, "ready", msg)
            C->>C: refresh_devices()
        else connect 失败
            C->>F: to_failed(err)
            C-->>V: errorOccurred("无线连接失败", err)
        end
    else tcpip 失败
        C->>F: to_failed(err)
        C-->>V: errorOccurred("adb tcpip 失败", err)
    end
```

### ③ 预设加载流程（视图→PresetManager→回填视图）
```mermaid
sequenceDiagram
    participant V as PresetPanel/视图
    participant C as AppController
    participant PM as PresetManager
    participant T as Tabs/CommandPanel

    V->>C: load_preset(name)
    C->>PM: load(name)
    PM-->>C: state_dict
    C->>C: apply_preset(state_dict)  // 替换 self.state
    C-->>V: stateChanged(state_dict)
    V->>T: apply_state(state_dict)  // 各 Tab 回填控件
    C-->>V: commandChanged(build_args)
    V->>T: CommandPanel.set_command(...)
```

### ④ 设备刷新异步流程
```mermaid
sequenceDiagram
    participant V as DeviceBar/视图(启动或点刷新)
    participant C as AppController
    participant W as AdbWorker(线程)
    participant D as DeviceBar

    V->>C: refresh_devices()
    C->>W: run_list_devices()
    W-->>C: finished(devices, err)
    C-->>V: devicesChanged(devices, err)
    V->>D: set_devices(devices)  // 只读下拉 + 芯片项
    alt err
        C-->>V: statusMessage("设备刷新失败: " + err)
    end
```

---

## 5. 任务列表（有序、含依赖、按实现顺序）

> 供后续工程师使用。每条含【任务 / 依赖 / 产出文件 / 验收】。仅列任务，不写代码。

**T1 · 项目基础设施与接口契约**
- 依赖：无
- 产出：`requirements.txt`【新】、`app/__init__.py`【新】、`app/signals.py`【新】、`core/__init__.py`【保留确认】、`ui/__init__.py`【保留确认】
- 验收：`pip install -r requirements.txt` 通过；`app/signals.py` 定义全部信号类与 state 键名/连接态枚举常量且可被导入；确立 state 字典结构与信号命名规范（写入共享知识）。

**T2 · 组件库 widgets.py（复用工厂 + LogHighlighter + TitleBar）**
- 依赖：T1（主题 token）
- 产出：`ui/widgets.py`【新】
- 验收：`_check/_combo/_line/_int/_group` 工厂返回控件并按 key 注册；`LogHighlighter`/`TitleBar` 从 main_window 搬移且可用；不依赖 controller；不硬编码色值（全部引用 `theme.py`）。

**T3 · 逻辑层核心（AppController + 状态机 + 异步 Worker + PresetManager）**
- 依赖：T1（signals/state）
- 产出：`app/controller.py`【新】、`app/connection_fsm.py`【新】、`workers/adb_worker.py`【新】、`core/presets.py`【小改：PresetManager + rename/delete】、`tests/`【新：controller/fsm/presets 单测】
- 验收：`AppController` 可被导入且逻辑可单测（不强制依赖 `QApplication` 运行）；`set_value` 更新 state 并 `emit commandChanged`；`refresh_devices`/`connect_wireless`/`back_to_usb` 全部走 `AdbWorker` 子线程、不阻塞主线程；`ConnectionStateMachine` 5 态迁移正确 `emit`；日志 fps/码率正则解析生效；`PresetManager` 增删改查可用；**本次即补 `tests/` 基础用例**（覆盖 state 更新、状态机迁移、PresetManager 增删改查、信号发射），`pytest` 全绿。

**T4 · 视图层拆分（薄 MainWindow + 6 Tab + 设备/命令/日志面板）**
- 依赖：T2（widgets）、T3（controller 接口/信号）
- 产出：`ui/main_window.py`【大改 ≤250 行】、`ui/tabs/base_tab.py` + 6 个 tab【新】、`ui/device_bar.py`【新】、`ui/command_panel.py`【新】、`ui/log_panel.py`【新】、`main.py`【小改：注入 controller】
- 验收：`MainWindow` ≤250 行；内部**无任何** `adb.*`/`QProcess`/`subprocess` 直接调用；6 个 Tab 各自构建控件并经 `BaseTab` 契约回填（`apply_state`）；命令预览常驻右侧且可复制；日志级别着色 + 封顶 1000 行；设备栏去除 editable 双触发（只读下拉 + 刷新）。

**T5 · 预设交互重构（下拉 + 管理弹窗）**
- 依赖：T3（PresetManager slots）、T4（面板挂载点）
- 产出：`ui/preset_panel.py`【新】、`core/presets.py`【已改】
- 验收：底部操作栏下拉 `[▾]` 选择即套用；`[管理]` 弹窗支持增/删/改名/复制；首页一键切换；加载后视图经 `stateChanged` 回填。

**T6 · 基础/专家分层 + 状态可见性 + 校验（P1-1/3/4/5）**
- 依赖：T4
- 产出：`ui/main_window.py`【布局改：基础/专家切换】、`ui/status_banner.py`【新】、`ui/tabs/*`【分层归属调整】、`ui/device_bar.py`【只读下拉+刷新+未填IP禁用】、`ui/widgets.py`【内联校验 widget】、状态机接 `errorOccurred`
- 验收：首屏默认**基础层**，基础层聚合常用项 = 连接 / 画质（编解码器·最大尺寸·码率·帧率·**裁剪**·**捕获方向**·**无视频**） / 录制开关 / 启动；参数密度较现状 6 Tab 全展开显著下降；专家模式展开隐藏项（音频精细/控制精细/窗口定位渲染/副屏/屏保/无窗口）；连接状态机持久可见；**错误以顶部红条**呈现 ≥3s + 查看日志入口；多设备独立状态（芯片项）；IP/裁剪/数值范围内联校验；`wifiOpt` 开启时以 **Toast** 提示已覆盖。

**T7 · 布局候选 B 主方案 + 窄屏降级候选 A + 集成联调**
- 依赖：T4、T5、T6
- 产出：`ui/main_window.py`【左右分栏布局 + 响应式降级】、可能 `ui/command_panel.py`/`ui/log_panel.py`【容器调整】
- 验收：窗口 ≥1100px 时左右分栏（左参数 / 右命令+日志，命令预览默认展开）；**<1100px 自动降级**候选 A（上下布局，命令/日志默认折叠为底部抽屉，点击展开）；全链路联调：启动/停止/无线连接状态机/预设加载/设备刷新/错误横幅均通过。

---

## 6. 依赖包列表

| 包 | 版本建议 | 用途 | 类型 |
|---|---|---|---|
| PyQt6 | >=6.6.0（当前生态 6.7.x） | GUI 框架（QWidgets/QProcess/信号槽），保持不换 | 运行时 |
| pytest | >=8.0 | 对解耦后的 `AppController`/`ConnectionStateMachine`/`PresetManager` 做单测（P2 前建议先补，因已可测） | 开发 |
| qasync | **不引入** | 本次采用 QThread，无需 asyncio 事件循环 | — |

> `core/adb.py` 的 `subprocess`、`core/presets.py` 的 `json`、日志正则 `re` 均为 Python 3.12 标准库，无额外依赖。`requirements.txt` 仅列 `PyQt6` + 开发依赖。

---

## 7. 共享知识（跨文件约定）

- **主题 token 复用**：唯一来源 `ui/theme.py` 的 `COLOR_*` 与 `THEME_QSS`。所有新建控件**不得硬编码色值**；自定义控件用 `setObjectName(...)` 复用现有 QSS 钩子（`#launch_btn`/`#stop_btn`/`#segmented`/`#seg_item`/`#title_bar`）。专家层/横幅/校验色如需新增，只在 `theme.py` 追加 token，并在 QSS 中扩展。
- **state 字典结构约定**（沿用现有 `_default_state()` 字段，新增少量键）：
  - 连接：`device, connMode(usb/wifi), tcpip, ip, port, displayId`
  - 画质：`wifiOpt, vcodec, maxSize, bitrate, maxFps, crop, capOri, noVideo`
  - 音频：`audio, noAudioPlay, acodec, abitrate, abuffer`
  - 控制：`control, otg, keyboard, mouse, gamepad, showTouches, turnOff, stayAwake, powerOff`
  - 录制：`record, recPath, recFmt`
  - 窗口：`fullscreen, ontop, borderless, noWindow, winTitle, renderFit, noSaver, winX/Y/W/H`
  - 新增：`preset_name`（当前预设名）、`expertMode`（基础/专家，bool，默认 False）
  - 连接态 `connState` 不放进 state 字典，由 `ConnectionStateMachine.current` 单独管理。
- **信号命名规范**（全部定义在 `app/signals.py`）：controller 发射用"已完成/已变化"语义——`commandChanged(str)`、`logLine(str)`、`connStateChanged(serial, state, msg)`（**serial 为设备序列号，便于后续多设备扩展；本次单设备可传空串**）、`runStateChanged(running, fps, br)`、`devicesChanged(list, err)`、`errorOccurred(title, detail)`、`stateChanged(dict)`、`statusMessage(str)`（瞬态）。Tab→controller 用 `BaseTab.valueChanged(key, value)`。
- **异步线程约定**：所有 adb 调用（`list_devices/tcpip/connect/usb`）、设备刷新、无线连接、切回 USB **必须走 `AdbWorker` 子线程**；结果经 `finished/error` 信号回主线程，**禁止在 UI 线程同步调用 `subprocess`**。`QProcess`（scrcpy 运行）仍由 controller 在主线程 `launch_qprocess` 拉起（QProcess 本身异步，不阻塞）。
- **日志解析归属**：正则解析 fps/码率（`(\d+(?:\.\d+)?)\s*Mbps`、`(\d+)\s*fps`）放在 `AppController._parse_log`，视图 `LogPanel` 只负责 `append_line` 与着色，**不解析**。
- **错误/Toast 规范**：瞬态提示用 `statusMessage`（状态栏）；**持久错误**用 `errorOccurred(title, detail)` → `StatusBanner` 以**顶部红条**呈现（不遮挡参数区），要求 ≥3s 可见、可手动关闭、带"查看日志"入口；连接失败同时驱动 `ConnectionStateMachine.to_failed` 并禁用连接按钮。
- **wifiOpt 覆盖提示形态（已定）**：开启"无线优化"静默覆盖手动码率/分辨率时，采用 **Toast** 形态提示（非行内 label），由独立 toast 组件呈现，文案如"无线优化已覆盖手动码率/分辨率"。
- **预设存储路径（已定）**：维持现状——非 frozen 时与源码同目录 `presets/`；frozen 时走用户目录 `~/.scrcpy-gui/presets`。本次不统一到用户目录。
- **命令预览**：右侧栏常驻、`QPlainTextEdit` 只读、底色 `COLOR_PANEL(#050506)`、带复制按钮；文本 = `scrcpy ` + ` `.join(build_args(state))`。
- **窗口与布局**：`MainWindow` 默认宽 ≥1100px；候选 B 左右分栏为主，**<1100px 自动降级**候选 A 上下布局（命令/日志默认折叠为底部抽屉）。保留现有无边框自定义标题栏。

---

## 8. 待明确事项（已全部拍板 ✅ · 2026-07-23 用户决议）

> 以下 10 项原开放问题已由用户拍板，本方案相关章节（第 1/2/3/4/5/7 节）已据决议同步更新。

1. **窄屏降级断点阈值** ✅ **<1100px 自动降级候选 A**（主理人代定，与"主窗口 ≥1100px"对齐）；降级后命令/日志**默认折叠**为底部抽屉，点击展开。
2. **基础层"画质"范围** ✅ **裁剪 / 捕获方向 / 无视频 全部归基础层**（用户决议"都归基础"）。基础层 = 连接 / 画质（编解码器·最大尺寸·码率·帧率·裁剪·捕获方向·无视频） / 录制开关 / 启动；专家层 = 音频精细 / 控制精细 / 窗口定位渲染 / 副屏 / 屏保 / 无窗口。
3. **预设存储路径** ✅ **维持现状，与源码同目录 `presets/`**（非 frozen 时）；frozen 时走 `~/.scrcpy-gui/presets`。本次不统一到用户目录。
4. **wifiOpt 覆盖提示形态** ✅ **Toast**（非行内 label）；独立 toast 组件呈现"无线优化已覆盖手动码率/分辨率"。
5. **错误横幅位置/形态** ✅ **顶部红条**（不遮挡参数区），持久 ≥3s、可手动关闭、带"查看日志"入口。
6. **连接态与运行态是否合并为一个 FSM** ✅ **分开**（维持原设计）：连接由 `ConnectionStateMachine` 单独管理，运行态由 `runStateChanged` 正交管理。
7. **多设备并行（P2-3）接口预留** ✅ **`connStateChanged` 携带 `serial` 参数**（本次单设备传空串），为后续多设备独立状态/独立启动预留扩展点；本次仍单 device，不实现并行启动。
8. **运行时依赖最小化** ✅ **确认不引入 qasync / 任何其他运行时库**，仅 PyQt6 + 开发依赖 pytest。
9. **测试基线** ✅ **本次 T 阶段即补 `tests/` 基础用例**（覆盖 AppController 状态更新、ConnectionStateMachine 迁移、PresetManager 增删改查、信号发射）；P0/P1 验收含"controller 单测通过"。
10. **`core/adb.py` 超时** ✅ **保持 20s 超时**；进度反馈细节由 `connStateChanged` 状态文案落地（"tcpip 中…" / "connect 中…" / "已就绪，可拔线启动"），具体文案在 UI 评审微调。

---

> 合规声明：本方案为纯设计输出，**未创建/编辑任何源文件**，仅基于现有代码实证给出重构蓝图。所有 Mermaid 图（classDiagram / 4 个 sequenceDiagram）已内嵌上文，可直接粘贴至支持 Mermaid 的文档/看板渲染。
