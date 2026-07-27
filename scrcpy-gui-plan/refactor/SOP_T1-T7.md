# scrcpy-gui 界面重构 · T1–T7 标准化 SOP（标准作业流程）

> 文档性质：**治理 / 管控文档（纯文档，不写业务代码）**。
> 作用：作为后续从 T1 走到 T7 的**总蓝图与管控框架**，定义角色、原则、阶段动作、追踪机制、质量关卡与衔接保障。
> 上游依据：`ARCHITECTURE.md`（架构师 高见远 已定稿的 T1–T7 任务定义、文件结构、类图、4 个时序图、共享知识）、`PRD.md`（产品经理 许清楚 的需求优先级 P0/P1/P2）、`docs/PROJECT_IMPLEMENTATION_PLAN.md`（文档风格参考）。
> 汇编负责人：主理人 齐活林（Delivery Director）。
> 生成日期：本 SOP 为落地团队启用文档，时间节点一律用语义里程碑表达，不写真实日历日期。

---

## 1. 文档目的与范围

### 1.1 目的
把已定稿的架构方案（`ARCHITECTURE.md` 的 T1–T7）转化为**可执行、可追踪**的标准作业流程，让多智能体落地团队"按图施工、按卡验收、按里程碑解锁"。

### 1.2 范围
- **管控范围**：T1（基础设施/契约）→ T2（组件库）→ T3（逻辑层核心）→ T4（视图拆分）→ T5（预设交互）→ T6（基础/专家分层+状态可见性+校验）→ T7（布局 B 主方案+窄屏降级+集成联调）的**全量落地**。
- **本 SOP 交付物**：角色职责矩阵、八要素阶段章节、知识传递机制、进度追踪机制、质量关卡、T1→T7 衔接保障表。
- **本 SOP 不产出**：任何业务源代码、任何 UI 运行实例。代码由工程师在对应 T 阶段按本 SOP 执行。
- **不写业务代码声明**：本文件仅定规矩与追踪，是"施工总蓝图 + 监理手册"，不是"施工本身"。

### 1.3 与上游文档关系
| 文档 | 角色 | 本 SOP 引用方式 |
|------|------|----------------|
| `ARCHITECTURE.md` | 架构方案（含 T1–T7 定义、类图、时序图、共享知识） | 作为各阶段"关键步骤/交付物/验收"的权威来源，本 SOP 不照搬，而是**细化六/八要素** |
| `PRD.md` | 需求池 P0/P1/P2 | 作为"验收标准 / 风险评估"的优先级来源 |
| `docs/PROJECT_IMPLEMENTATION_PLAN.md` | 自动无线连接投屏计划（已落地 `tests/test_adb.py`） | 仅作文档风格参考；其 `on_auto_wifi_cast` 阻塞逻辑待 T3 迁入 `AdbWorker` |

---

## 2. 团队组建与角色职责

本落地团队沿用多智能体 SOP 框架，固定 **4 角色 + 1 协调**。除产品经理为按需介入外，其余 4 角色贯穿 T1–T7 全周期。

### 2.1 角色总表
| 角色 | 姓名（代号） | 核心职责 | 贯穿阶段 |
|------|-------------|----------|----------|
| 主理人 / 交付总监 | 齐活林 | 总编排、跨阶段知识中转、进度追踪、质量关卡守门（工程师 IS_PASS + QA 路由判定）、**双验证（grep 关键符号 + 跑 pytest）** | 全阶段（M1–M7） |
| 架构师 | 高见远 | 维护 `app/signals.py` 契约与共享知识；T1/T2 接口评审；阶段间接口一致性把关 | 全阶段（侧重 T1/T2/T3 契约） |
| 工程师 | 寇豆码 | 按 T 任务批量写代码；每阶段结束做 `IS_PASS: YES/NO` 全局一致性审查 | 全阶段 |
| QA 工程师 | 严过关 | 每阶段补/跑测试；做智能路由判定（Engineer / QA / NoOne）；最多 2 轮 | 全阶段 |
| （可选）产品经理 | 许清楚 | 仅当需求/契约出现歧义时介入澄清 | 非驻场，按需 |

### 2.2 各阶段"负责人 / 协同 / QA"分配矩阵
> 统一约定：**owner = 工程师（寇豆码）**；**reviewer = 架构师（高见远）**；**QA = 严过关**；**主理人 = 中转 + 追踪 + 双验证**。架构师在 T1/T2 额外担任"契约设计者/评审人"，在 T3/T4 担任"接口一致性把关人"。

| 阶段 | Owner（写码） | Reviewer（评审） | QA（测试+路由） | 主理人（编排/验证） | 特别说明 |
|------|--------------|------------------|----------------|---------------------|----------|
| T1 | 寇豆码 | 高见远（契约评审 + 共同定稿 `signals.py`） | 严过关（校验 `signals.py` 可导入、枚举/键名齐全） | 齐活林（中转、grep `state` 键/信号名） | 架构师是契约真源维护者 |
| T2 | 寇豆码 | 高见远（评审是否零硬编码色值、是否依赖 controller） | 严过关（组件导入 + 复用工厂冒烟） | 齐活林 | 依赖 T1 `theme.py` token |
| T3 | 寇豆码 | 高见远（评审 slot 签名 = T4 接入契约） | 严过关（补 controller/fsm/presets 单测，跑 pytest） | 齐活林（grep `pytest` 全绿） | 逻辑层核心，测试基线起点 |
| T4 | 寇豆码 | 高见远（评审 `MainWindow` ≤250 行、无 `adb.*`/`QProcess`/`subprocess` 直调） | 严过关（导入 6 Tab、`MainWindow` 冒烟） | 齐活林（grep 禁调用 + 行数核查） | 视图拆分，行数红线 |
| T5 | 寇豆码 | 高见远（评审 `stateChanged` 回填契约） | 严过关（预设增删改查交互单测） | 齐活林 | 依赖 T3/T4 挂载点 |
| T6 | 寇豆码 | 高见远（评审基础/专家 state 键、校验 widget 契约） | 严过关（分层/校验/横幅单测） | 齐活林 | 依赖 T4 |
| T7 | 寇豆码 | 高见远（评审布局 B + 降级断点 1100px） | 严过关（全链路联调用例） | 齐活林（grep 布局 + 集成跑测） | 依赖 T4/T5/T6 |

---

## 3. 总体原则

落地全过程遵守以下不可妥协的工程原则（来自 `ARCHITECTURE.md` 决策与 PRD 痛点）：

1. **MVP 解耦四层**：视图（`ui/`）/ 逻辑（`app/`）/ 工具（`core/`，沿用）/ 异步（`workers/`）四层清晰分离；`MainWindow` 只做"壳"（布局 + 渲染 + 事件转发），绝不直接 `subprocess`/`QProcess`/`adb.*`（满足 P0-2）。
2. **最小运行时依赖**：仅 `PyQt6`（`>=6.6.0`）+ 开发依赖 `pytest`；**不引入 qasync**，无线连接/设备刷新走 `QThread + QObject Worker`（满足决策 #8）。
3. **20s 超时保异步**：`core/adb.py` 维持 `subprocess.run(timeout=20)`；所有 adb 调用经 `AdbWorker` 子线程，结果经 `finished/error` 信号回主线程，**禁止 UI 线程同步调 subprocess**（满足 P0-3）。
4. **命令预览常驻**：右侧栏常驻、`QPlainTextEdit` 只读、`COLOR_PANEL(#050506)` 底色、带复制按钮；文本 = `scrcpy ` + ` `.join(build_args(state))（满足 P0-4）。
5. **基础/专家分层**：首屏默认**基础层**（连接 / 画质：编解码器·最大尺寸·码率·帧率·裁剪·捕获方向·无视频 / 录制开关 / 启动）；专家层展开隐藏项；`expertMode` 记入 state（满足 P1-1）。
6. **错误顶部红条**：持久错误走 `errorOccurred(title, detail)` → `StatusBanner` 顶部红条呈现，**≥3s 可见、可手动关闭、带"查看日志"入口**（满足 P1-3、决策 #5）。
7. **wifiOpt 用 Toast**：开启"无线优化"静默覆盖手动码率/分辨率时，以 **Toast** 提示"无线优化已覆盖手动码率/分辨率"，非行内 label（满足 P1-5、决策 #4）。
8. **预设同目录**：非 frozen 时与源码同目录 `presets/`；frozen 时 `~/.scrcpy-gui/presets`，本次不统一到用户目录（满足决策 #3）。
9. **唯一真源**：颜色唯一真源 `ui/theme.py`；信号/枚举唯一真源 `app/signals.py`；state 字典结构写于 `signals.py` 顶部注释或共享知识文档。所有新建控件**不得硬编码色值**。
10. **可测优先**：T3 即补 `tests/` 基础用例，解耦后的 `AppController`/`ConnectionStateMachine`/`PresetManager` 必须可单测，`pytest` 全绿（满足决策 #9）。

---

## 4. T1–T7 逐阶段标准化章节

> 每阶段固定八子节：**阶段目标 / 关键步骤 / 所需资源 / 负责人与协同 / 交付物 / 时间节点 / 验收标准 / 风险评估及应对措施**。
> 时间节点一律用语义里程碑 `M1(T1完成) → M2(T2完成) → … → M7(T7完成)` 表达，**不写真实日历日期**。

---

### 4.1 T1 · 项目基础设施与接口契约

#### 阶段目标
搭好重构地基：建立 `requirements.txt`、四个包标识文件，并在 `app/signals.py` 中**集中定义全部信号类、state 键名、连接态枚举常量**，确立 state 字典结构与信号命名规范（写入共享知识），作为后续 T2–T7 的唯一契约真源。

#### 关键步骤（有序、可操作）
1. 新建 `requirements.txt`，仅列 `PyQt6>=6.6.0` + 开发依赖 `pytest>=8.0`（不列 qasync）。
2. 新建 `app/__init__.py`（包标识，可空或导出版本串）。
3. 新建 `app/signals.py`，定义：
   - `class ControllerSignals(QObject)` 含 8 个信号：`commandChanged(str)`、`logLine(str)`、`connStateChanged(serial:str, state:str, msg:str)`、`runStateChanged(running:bool, fps:str, br:str)`、`devicesChanged(list, err:str)`、`errorOccurred(title:str, detail:str)`、`stateChanged(dict)`、`statusMessage(str)`。
   - `class ConnState(Enum)`：`IDLE/TCPIP/CONNECTING/READY/FAILED`。
   - 常量：`STATE_KEYS`（连接/画质/音频/控制/录制/窗口全键名列表）、`EXPERT_DEFAULT_FALSE`、`PRESET_KEY` 等。
   - 顶部注释块写明 **state 字典结构**（连接/画质/音频/控制/录制/窗口分组 + 新增 `preset_name`/`expertMode`；`connState` 不进 state）。
4. 确认 `core/__init__.py`（当前 0 字节，保留）、`ui/__init__.py`（保留）存在且可导入。
5. 运行 `pip install -r requirements.txt`，`python -c "from app.signals import ControllerSignals, ConnState, STATE_KEYS"` 验证可导入。
6. 将 state 结构 + 信号命名规范写入共享知识文档（或 `signals.py` 顶部），提交主理人中转。

#### 所需资源
- 文件：`requirements.txt`【新】、`app/__init__.py`【新】、`app/signals.py`【新】、`core/__init__.py`【保留确认】、`ui/__init__.py`【保留确认】。
- 依赖包：PyQt6 `>=6.6.0`、pytest `>=8.0`。
- 环境：managed python venv（Python 3.12）+ PyQt6 + pytest。
- 参考：`ARCHITECTURE.md` 第 3 节（类图信号签名）、第 7 节（共享知识 state 结构 / 信号命名规范）。

#### 负责人与协同
- **Owner**：寇豆码（写契约文件）。
- **Reviewer**：高见远（契约设计者 + 评审，确保信号签名/枚举/键名与 `ARCHITECTURE.md` 完全一致）。
- **QA**：严过关（校验 `signals.py` 可导入、枚举 5 态齐全、`STATE_KEYS` 覆盖全部分组键）。
- **主理人**：齐活林（中转、grep 信号名/state 键一致性、双验证导入）。

#### 交付物
- 文件清单：`requirements.txt`、`app/__init__.py`、`app/signals.py`（含共享知识注释）。
- 含 tests：否（T1 仅为契约，可导入校验即可；冒烟由 QA 手测导入）。
- 阶段交付包（见第 5 节）：`app/signals.py` 源码 + 接口契约 notes（信号签名 / state 键 / 文件职责）。

#### 时间节点
- 前置依赖：无（起点）。
- 里程碑：`M1(T1完成)`。
- 建议 effort：**≈ 0.5 人日**（契约设计 + 文件落地 + 导入验证）。架构师评审可并行 0.2 人日。

#### 验收标准（可勾选 checklist）
- [ ] `pip install -r requirements.txt` 通过，仅含 PyQt6 + pytest，无 qasync。
- [ ] `app/signals.py` 可被 `python -c` 导入，无 ImportError。
- [ ] `ControllerSignals` 定义全部 8 个信号，签名与 `ARCHITECTURE.md` 类图一致（含 `connStateChanged(serial, state, msg)`）。
- [ ] `ConnState` 枚举含 `IDLE/TCPIP/CONNECTING/READY/FAILED` 五态。
- [ ] `STATE_KEYS` 覆盖连接/画质/音频/控制/录制/窗口全部键，含新增 `preset_name`、`expertMode`。
- [ ] `signals.py` 顶部注释明确 state 字典结构，且注明 `connState` 不进 state。
- [ ] `app/__init__.py`、`core/__init__.py`、`ui/__init__.py` 均可导入。
- [ ] 共享知识文档/注释已更新，主理人已签收中转。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 信号签名与 `ARCHITECTURE.md` 类图不一致，导致 T4 接入返工 | 架构师在 T1 评审时逐条比对类图 8 信号签名；主理人 grep 双方键名一致性 |
| ② state 键遗漏（如新增 `expertMode`/`preset_name` 漏定义），T6 分层无键可用 | T1 即把全部键（含 T6 基础/专家所需）一次性定义进 `STATE_KEYS`，QA 校验覆盖 |
| ③ `requirements.txt` 误引入 qasync，破坏"最小依赖"原则 | 架构师 + 主理人双查依赖清单，明确"零运行时新增库"红线 |

---

### 4.2 T2 · 组件库 widgets.py（复用工厂 + LogHighlighter + TitleBar）

#### 阶段目标
建立可复用的 UI 组件库 `ui/widgets.py`：提供字段构造工厂（`_check/_combo/_line/_int/_group`）、从 `main_window.py` 搬移并重用的 `LogHighlighter` 与 `TitleBar`，**零硬编码色值、零 controller 依赖**，为 T4 的 6 个 Tab 与各类面板提供统一构件。

#### 关键步骤（有序、可操作）
1. 新建 `ui/widgets.py`，定义 `WidgetFactory`（静态/模块函数）：
   - `make_check(text, key) -> QCheckBox`；`make_combo(label, key, opts) -> (QLabel, QComboBox)`；`make_line(label, key) -> (QLabel, QLineEdit)`；`make_int(label, key) -> (QLabel, QSpinBox/QLineEdit)`；`make_group(parent, title) -> QVBoxLayout`。
   - 每个工厂返回控件并通过某种注册机制（如返回 `(widget, key)` 或暴露 `register` 钩子）供 `BaseTab` 按 key 注册（契约在 T4 细化，T2 先提供"返回控件 + 携带 key"的最小形态）。
2. 从 `ui/main_window.py`（当前 749 行）搬移 `LogHighlighter`（级别着色：INFO 白/WARN 琥珀/DEBUG 灰/ERROR 红）与 `TitleBar`（无边框自绘标题栏）至 `widgets.py`，保持功能不变。
3. 全文件检索，**所有色值改为引用 `ui/theme.py` 的 `COLOR_*` / `THEME_QSS`**，不出现裸 hex。
4. 确认 `widgets.py` **不 import `app.controller`、不 import `app.signals`**（纯视图构件，解耦逻辑层）。
5. 冒烟：`python -c "from ui.widgets import WidgetFactory, LogHighlighter, TitleBar"` 通过。

#### 所需资源
- 文件：`ui/widgets.py`【新】（来源：`ui/main_window.py` 现有 `LogHighlighter`/`TitleBar` + 新增工厂）。
- 依赖：`ui/theme.py`（沿用，提供 token）。
- 环境：venv + PyQt6。
- 参考：`ARCHITECTURE.md` 第 2 节文件列表、第 3 节 `WidgetFactory` 类图；`ui/theme.py` 现有 `COLOR_*`。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（重点评审：零硬编码色值、零 controller 依赖、工厂返回契约）。
- **QA**：严过关（导入冒烟 + 工厂返回类型检查）。
- **主理人**：齐活林（grep 裸 hex 色值 / `app.` import，双验证）。

#### 交付物
- 文件清单：`ui/widgets.py`。
- 含 tests：否（UI 构件以导入 + 冒烟为主，交互测试留 T4）。
- 阶段交付包：源码 + 接口契约 notes（工厂返回形态 / 色值引用规范）。

#### 时间节点
- 前置依赖：`M1(T1完成)`（需 `theme.py` token 已存在 —— token 属 T1 前既存文件，T2 仅扩展）。
- 里程碑：`M2(T2完成)`。
- 建议 effort：**≈ 1 人日**（搬移 + 工厂 + 去硬编码）。

#### 验收标准（可勾选 checklist）
- [ ] `_check/_combo/_line/_int/_group` 五个工厂均返回控件并按 key 可注册（返回携带 key）。
- [ ] `LogHighlighter` 级别着色 4 档（INFO/WARN/DEBUG/ERROR）与现状一致。
- [ ] `TitleBar` 无边框自绘标题栏功能不变，可被独立 import。
- [ ] `widgets.py` 全文无 `import app.controller` / `from app.signals` 等逻辑层依赖。
- [ ] `widgets.py` 全文无色值硬编码（grep 裸 hex 为 0 命中，全部引用 `theme.py`）。
- [ ] 可被 `python -c` 导入，无 ImportError。
- [ ] 主理人 grep 双验证通过（无裸 hex、无 `app.` import）。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 搬移 `LogHighlighter`/`TitleBar` 时破坏现有行为（如着色正则、拖拽逻辑） | 先 git/备份现状；搬移后做最小冒烟（构造 + 着色一行日志）；架构师比对行为 |
| ② 工厂"按 key 注册"形态未定，与 T4 `BaseTab.register(key, widget)` 不匹配 | T2 仅先交付"返回控件 + 携带 key"；`BaseTab.register` 契约在 T4 与架构师对齐，T2 预留扩展 |
| ③ 残留裸 hex 色值（如 `#22C55E` 直接写死） | 主理人 grep 裸 hex 强制为 0；所有颜色走 `theme.COLOR_*` |

---

### 4.3 T3 · 逻辑层核心（AppController + 状态机 + 异步 Worker + PresetManager）

#### 阶段目标
落地解耦的逻辑层核心：`AppController`（MVP Presenter，持有 state、编排 `AdbWorker`、管 `QProcess`、解析日志、驱动 `ConnectionStateMachine`）、`ConnectionStateMachine`（5 态枚举状态机）、`AdbWorker`（QThread 异步封装 adb）、`PresetManager`（增删改查 + rename/delete），**并即补 `tests/` 基础单测，pytest 全绿**——这是整个重构的"可测性"起点（满足 P0-2/P0-3、决策 #9）。

#### 关键步骤（有序、可操作）
1. 新建 `app/controller.py`：`AppController(QObject)` 持有 `dict state`、`ConnectionStateMachine fsm`、`AdbWorker worker`、`PresetManager presets`；实现 public slot：`set_value(key, value)`（更新 state 并 `emit commandChanged`）、`refresh_devices()`、`connect_wireless()`、`back_to_usb()`、`launch()`、`stop()`、`load_preset/save_preset/rename_preset/delete_preset(name)`；内部 `_on_log(line)` → `_parse_log(line)`（正则解析 fps/码率，放逻辑层，视图不解析）。
2. 新建 `app/connection_fsm.py`：`ConnectionStateMachine(QObject)` + `ConnState` 枚举（自 T1 引入），5 态迁移 `to_tcpip/to_connecting/to_ready/to_failed/reset` 均 `emit stateChanged(str, str)`；与 GUI 解耦。
3. 新建 `workers/adb_worker.py` + `workers/__init__.py`：`AdbWorker(QObject)` 用 `moveToThread` 模式，`run_list_devices/run_tcpip/run_connect/run_usb` 调 `core/adb.py` 同步函数（保留 20s 超时），结果经 `finished(tuple)` / `error(str)` 回主线程。
4. 小改 `core/presets.py`：重构为 `PresetManager` 类，`save/load/list` + **新增 `rename(old, new)` / `delete(name)`**；保留向后兼容函数。
5. 新建 `tests/`：`test_controller.py`（state 更新 + `commandChanged` 发射 + `set_value` 不依赖 `QApplication` 运行）、`test_connection_fsm.py`（5 态迁移正确 emit）、`test_presets.py`（PresetManager 增删改查）、`test_log_parse.py`（fps/码率正则）。**注意**：`tests/test_adb.py` 已存在（来自自动无线连接计划），保留不破坏。
6. 跑 `pytest` 全绿；`python -c "from app.controller import AppController"` 可导入且逻辑可单测（不强制 `QApplication`）。

#### 所需资源
- 文件：`app/controller.py`【新】、`app/connection_fsm.py`【新】、`workers/adb_worker.py`【新】、`workers/__init__.py`【新】、`core/presets.py`【小改】、`tests/test_controller.py` + `tests/test_connection_fsm.py` + `tests/test_presets.py` + `tests/test_log_parse.py`【新】。
- 依赖：`app/signals.py`（T1）、`core/adb.py`/`core/launcher.py`（沿用）、pytest。
- 环境：venv + PyQt6 + pytest。
- 参考：`ARCHITECTURE.md` 第 1.2/1.3/1.4 节（机制与选型）、第 3 节类图（AppController 信号/方法）、第 4 节时序图 ①②③。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（评审 `AppController` public slot 签名 = **T4 接入契约**，确保与类图一致）。
- **QA**：严过关（补测试 + 路由判定；最多 2 轮）。
- **主理人**：齐活林（grep `pytest` 全绿 + 信号签名比对）。

#### 交付物
- 文件清单：见"所需资源"文件列。
- 含 tests：**是**（controller/fsm/presets/log_parse 基础用例，pytest 全绿）。
- 阶段交付包：源码 + `tests/` + **接口契约 notes（AppController public slot 签名表 = T4 接入契约）** + state 键使用说明。

#### 时间节点
- 前置依赖：`M1(T1完成)`（signals/state）。
- 里程碑：`M3(T3完成)`。
- 建议 effort：**≈ 2 人日**（最重逻辑层 + 测试基线；worker 线程保活需细致）。

#### 验收标准（可勾选 checklist）
- [ ] `AppController` 可被导入，逻辑可单测（不强制依赖 `QApplication` 运行实例）。
- [ ] `set_value(key, value)` 更新 `state` 并 `emit commandChanged`。
- [ ] `refresh_devices` / `connect_wireless` / `back_to_usb` 全部走 `AdbWorker` 子线程，不阻塞主线程（UI 线程无同步 `subprocess`）。
- [ ] `ConnectionStateMachine` 5 态迁移（`IDLE→TCPIP→CONNECTING→READY/FAILED`）正确 `emit stateChanged`。
- [ ] 日志 fps/码率正则解析（`(\d+(?:\.\d+)?)\s*Mbps`、`(\d+)\s*fps`）生效，解析逻辑在 `AppController._parse_log`。
- [ ] `PresetManager` `save/load/list/rename/delete` 可用，向后兼容函数保留。
- [ ] `tests/` 基础用例覆盖 state 更新、状态机迁移、PresetManager 增删改查、信号发射，`pytest` 全绿（含已有 `test_adb.py` 不被破坏）。
- [ ] 主理人双验证：`grep -rn "subprocess.run" workers/` 仅命中 `core/adb.py` 经 worker 调用路径，UI 线程无同步阻塞。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 跨线程对象生命周期风险：worker 线程结束即被回收，信号丢失 | `AdbWorker` 用 `moveToThread` + 持有 `QThread` 引用，`finished` 信号保活；controller `start()` 后禁用按钮，`finished/error` 回主线程再更新状态 |
| ② `AppController` 单测被迫拉起 `QApplication`，破坏"可单测" | 信号/state/FSM 逻辑与 `QApplication` 解耦；测试用 `QObject` 直接构造，仅 slot 调用不触 GUI；`QProcess` 相关路径以 mock 隔离 |
| ③ `PresetManager` 重构破坏现有预设加载（向后兼容） | 保留原 `save/load` 函数签名；新增 `rename/delete`；测试覆盖旧格式读取 |
| ④ `tests/test_adb.py` 被误删/破坏（来自自动无线计划） | T3 明确"保留现有 test_adb.py"，CI/本地 `pytest` 一并验证 |

---

### 4.4 T4 · 视图层拆分（薄 MainWindow + 6 Tab + 设备/命令/日志面板）

#### 阶段目标
把 749 行的 `MainWindow` 上帝类拆为**薄视图壳（≤250 行）+ 6 个 Tab（`ui/tabs/*`）+ 设备栏 / 命令预览 / 日志面板**；`MainWindow` 仅做布局 + 渲染 + 事件转发，**内部无任何 `adb.*`/`QProcess`/`subprocess` 直接调用**（满足 P0-1/P0-2/P0-4）。

#### 关键步骤（有序、可操作）
1. 新建 `ui/tabs/__init__.py`、`ui/tabs/base_tab.py`：`BaseTab(QWidget)` 定义契约——`register(key, widget)`、`apply_state(state)`（回填控件）、`collect_state() -> dict`、`signal valueChanged(key, value)`。
2. 新建 6 个 Tab（均继承 `BaseTab`，用 T2 工厂构建控件并经 `apply_state` 回填）：`connection_tab.py`（连接）、`video_tab.py`（显示/画质）、`record_tab.py`（录制）、`audio_tab.py`（音频）、`control_tab.py`（控制）、`window_tab.py`（窗口）。
3. 新建 `ui/device_bar.py`：只读下拉（**去除 editable 双触发**，用芯片式设备项）+ 刷新按钮 + 连接按钮；信号 `connectClicked/deviceSelected/refreshClicked`，方法 `set_devices/set_conn_state/set_connect_enabled`。
4. 新建 `ui/command_panel.py`：常驻右侧、`QPlainTextEdit` 只读、`COLOR_PANEL` 底色、复制按钮；`set_command(str)` / `copy()`。
5. 新建 `ui/log_panel.py`：实时日志、`LogHighlighter` 级别着色、封顶 1000 行、`clear()`；只 `append_line` 不解析。
6. 大改 `ui/main_window.py`：**重写为薄壳（≤250 行）**：构造注入 `AppController`；`_build_layout()` 组装设备栏/6 Tab/命令/日志/状态栏；`_wire_signals()` 把 controller 8 信号连到 `on_*` 槽；`on_*` 槽只驱动子面板（不含业务/adb 逻辑）。
7. 小改 `main.py`：创建 `AppController` 并注入 `MainWindow`（原仅建 `MainWindow`）。

#### 所需资源
- 文件：`ui/main_window.py`【大改 ≤250 行】、`ui/tabs/base_tab.py` + 6 个 tab【新】、`ui/device_bar.py`【新】、`ui/command_panel.py`【新】、`ui/log_panel.py`【新】、`main.py`【小改】、`ui/tabs/__init__.py`【新】。
- 依赖：`ui/widgets.py`（T2）、`app/controller.py` + `app/signals.py`（T3）。
- 环境：venv + PyQt6 + pytest。
- 参考：`ARCHITECTURE.md` 第 2/3 节（文件列表、类图 MainWindow/BaseTab/各面板）、第 4 节时序图。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（评审 `MainWindow` ≤250 行、无 `adb.*`/`QProcess`/`subprocess` 直调、6 Tab 经 `BaseTab` 契约回填）。
- **QA**：严过关（导入 6 Tab、`MainWindow` 冒烟、命令预览可复制、日志封顶 1000 行）。
- **主理人**：齐活林（grep 禁用调用 + 行数核查 + 双验证）。

#### 交付物
- 文件清单：见"所需资源"文件列。
- 含 tests：以导入/冒烟为主（交互单测留 T5/T6）；可补 `tests/test_views_import.py`（6 Tab + 面板可 import）。
- 阶段交付包：源码 + 接口契约 notes（各面板 `set_*` 方法契约 / `BaseTab.apply_state` 回填契约 / `MainWindow` 信号连线表）。

#### 时间节点
- 前置依赖：`M2(T2完成)`（widgets）、`M3(T3完成)`（controller 接口/信号）。
- 里程碑：`M4(T4完成)`。
- 建议 effort：**≈ 2 人日**（拆 749→≤250 + 6 Tab + 3 面板 + main 注入）。

#### 验收标准（可勾选 checklist）
- [ ] `MainWindow` ≤ 250 行（实测行数红线）。
- [ ] `MainWindow` 内部**无任何** `adb.*` / `QProcess` / `subprocess` 直接调用（grep 命中为 0）。
- [ ] 6 个 Tab 各自构建控件并经 `BaseTab.apply_state` 回填；`python -c "import ui.tabs.video"` 通过。
- [ ] 命令预览常驻右侧、文本 = `scrcpy ` + ` `.join(build_args(state))、带复制按钮。
- [ ] 日志面板级别着色 + 封顶 1000 行 + 清空可用。
- [ ] 设备栏去除 editable 双触发（只读下拉 + 刷新），切换 `serial` 准确（无 `info (serial)` 误当序列号）。
- [ ] `main.py` 注入 `AppController` 到 `MainWindow`，启动可渲染（冒烟通过）。
- [ ] 主理人 grep 双验证：禁用调用 0 命中 + 行数 ≤250。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 薄视图行数超标（749→≤250 难压） | 拆为独立子面板委托（`device_bar`/`command_panel`/`log_panel`/各 Tab）；架构师评审行数，超则继续抽出子组件 |
| ② 拆 Tab 时遗留 `adb.*`/`QProcess` 直调在 MainWindow | 主理人 grep `subprocess`/`QProcess`/`adb\.` 强制 0 命中；业务全走 controller slot |
| ③ 各 Tab 回填与 state 键错位（如 video_tab 漏 `crop`/`capOri`） | `BaseTab.apply_state` 按 `STATE_KEYS`（T1）遍历；QA 校验每个 state 键都有对应控件回填 |
| ④ `main.py` 注入方式破坏现有启动 | 小改保留原启动流程，仅追加 controller 创建与注入；冒烟验证可启动 |

---

### 4.5 T5 · 预设交互重构（下拉 + 管理弹窗）

#### 阶段目标
用可视化 `PresetPanel`（底部操作栏下拉 `[▾]` + `[管理]` 弹窗）替代原 `QInputDialog` 的简陋交互，支持**选择即套用、增/删/改名/复制**，加载后经 `stateChanged` 回填视图（满足 P1-2）。

#### 关键步骤（有序、可操作）
1. 新建 `ui/preset_panel.py`：`PresetPanel(QWidget)`，含下拉 `[▾]`（列出预设名）+ `[管理]` 按钮；信号 `presetChosen(name)` / `manageRequested()`；方法 `set_presets(list)`。
2. `[管理]` 弹窗：支持**增（命名保存）/ 删（带确认）/ 改名 / 复制**；调用 `AppController` 对应 slot（`save_preset/delete_preset/rename_preset`，T3 已提供）。
3. 下拉选择即 `emit presetChosen(name)` → `MainWindow` 转发 `ctrl.load_preset(name)` → controller 发 `stateChanged` → 各 Tab `apply_state` 回填（含设备栏/分段控件）。
4. 复用 T3 已改的 `core/presets.py`（`PresetManager`），不重复实现存储逻辑。
5. 首页一键切换：下拉默认展示最近/当前预设（`preset_name` state 键），切换即回填。

#### 所需资源
- 文件：`ui/preset_panel.py`【新】、`core/presets.py`【已改（T3）】。
- 依赖：`app/controller.py`（`load_preset/save_preset/rename_preset/delete_preset` slot，T3）、`ui/widgets.py`（T2 工厂）、`ui/main_window.py` 挂载点（T4）。
- 环境：venv + PyQt6 + pytest。
- 参考：`ARCHITECTURE.md` 第 3 节 `PresetPanel` 类图、第 4 节时序图 ③；`PRD.md` P1-2。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（评审 `stateChanged` 回填契约、下拉/弹窗信号与 controller slot 对齐）。
- **QA**：严过关（预设增删改查交互单测 + 回填一致性）。
- **主理人**：齐活林（中转契约、双验证）。

#### 交付物
- 文件清单：`ui/preset_panel.py`（+ 依赖 T3 已改 `core/presets.py`）。
- 含 tests：补 `tests/test_preset_panel.py`（增删改查 + 加载回填）。
- 阶段交付包：源码 + 接口契约 notes（下拉/弹窗信号 → controller slot 映射）。

#### 时间节点
- 前置依赖：`M3(T3完成)`（PresetManager slots）、`M4(T4完成)`（面板挂载点）。
- 里程碑：`M5(T5完成)`。
- 建议 effort：**≈ 0.5 人日**（面板 + 弹窗 + 回填接线）。

#### 验收标准（可勾选 checklist）
- [ ] 底部操作栏下拉 `[▾]` 选择即套用（`presetChosen` → `load_preset`）。
- [ ] `[管理]` 弹窗支持增/删/改名/复制，删除有确认。
- [ ] 首页一键切换预设，加载后视图经 `stateChanged` 完整回填（含设备栏/分段控件/各 Tab）。
- [ ] 不重复实现存储逻辑，复用 `PresetManager`。
- [ ] `tests/test_preset_panel.py` 通过（增删改查 + 回填）。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 加载后部分控件未回填（多/缺键静默丢失） | 复用 T4 `BaseTab.apply_state` 按 `STATE_KEYS` 全量遍历；QA 校验加载前后 state 全键一致 |
| ② 删除预设无确认，误删 | 弹窗删除操作加 `QMessageBox` 二次确认 |
| ③ 下拉与 controller slot 命名错位 | 架构师评审信号→slot 映射表，主理人 grep 双方命名一致 |

---

### 4.6 T6 · 基础/专家分层 + 状态可见性 + 校验（P1-1/3/4/5）

#### 阶段目标
引入**基础/专家分层**（首屏默认基础层，聚合 80% 常用项，参数密度显著下降）、**连接状态机持久可见**、**错误顶部红条（≥3s + 查看日志入口）**、**多设备独立状态（芯片项）**、**IP/裁剪/数值范围内联校验**、**wifiOpt 开启 Toast 提示**（满足 P1-1/3/4/5、决策 #1/#2/#4/#5）。

#### 关键步骤（有序、可操作）
1. 布局改 `ui/main_window.py`：加入 `[基础|专家]` 一级切换（默认基础，`expertMode` 记入 state）；基础层聚合 = 连接 / 画质（编解码器·最大尺寸·码率·帧率·**裁剪**·**捕获方向**·**无视频**） / 录制开关 / 启动；专家层展开隐藏项（音频精细/控制精细/窗口定位渲染/副屏/屏保/无窗口）。
2. 新建 `ui/status_banner.py`：`StatusBanner(QWidget)`，`show_error(title, detail)`（顶部红条，≥3s 可见、可手动关闭、带"查看日志"入口）、`hide()`；接 `errorOccurred` 信号。
3. 调整 `ui/tabs/*` 分层归属：基础层 Tab 聚合常用，专家层项移入对应 Tab 的"专家分组"或独立专家 Tab 区。
4. 改 `ui/device_bar.py`：只读下拉 + 刷新 + **未填 IP 禁用连接按钮**；芯片式设备项支持多设备独立状态。
5. 在 `ui/widgets.py` 加**内联校验 widget**：IP 格式、裁剪 `W:H:X:Y`、数值范围校验，非法时控件旁红字提示并阻止启动。
6. 状态机接 `errorOccurred`：连接失败驱动 `ConnectionStateMachine.to_failed` 并禁用连接按钮，同时 `errorOccurred` → 顶部红条。
7. wifiOpt 开启时，由独立 Toast 组件呈现"无线优化已覆盖手动码率/分辨率"（非行内 label）。

#### 所需资源
- 文件：`ui/main_window.py`【布局改】、`ui/status_banner.py`【新】、`ui/tabs/*`【分层归属调整】、`ui/device_bar.py`【只读下拉+刷新+未填IP禁用】、`ui/widgets.py`【内联校验 widget】、状态机接 `errorOccurred`。
- 依赖：T4（基础壳 + 各 Tab + 设备栏）、T1 `signals.py`（`errorOccurred`/`connStateChanged(serial,...)`）、T3 FSM。
- 环境：venv + PyQt6 + pytest。
- 参考：`ARCHITECTURE.md` 第 7 节（错误/Toast/分层约定、决策 #1/#2/#4/#5）、`PRD.md` P1-1/3/4/5。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（评审基础/专家 state 键、`expertMode`、校验 widget 契约、错误/Toast 形态符合决策）。
- **QA**：严过关（分层切换单测、校验单测、横幅 ≥3s 单测、多设备状态单测）。
- **主理人**：齐活林（中转、双验证）。

#### 交付物
- 文件清单：见"所需资源"文件列。
- 含 tests：补 `tests/test_layering.py`（基础/专家切换 state）、`tests/test_validation.py`（IP/裁剪/数值校验）、`tests/test_status_banner.py`（红条 ≥3s）。
- 阶段交付包：源码 + 接口契约 notes（基础/专家键分组、校验 widget 接口、错误/Toast 形态规范）。

#### 时间节点
- 前置依赖：`M4(T4完成)`。
- 里程碑：`M6(T6完成)`。
- 建议 effort：**≈ 1.5 人日**（分层 + 横幅 + 校验 + Toast + 多设备状态）。

#### 验收标准（可勾选 checklist）
- [ ] 首屏默认**基础层**，`expertMode=False`；基础层聚合 = 连接/画质（含裁剪·捕获方向·无视频）/录制开关/启动。
- [ ] 参数密度较现状 6 Tab 全展开显著下降（≥50%，PRD P1-1）。
- [ ] 专家模式展开隐藏项（音频精细/控制精细/窗口定位渲染/副屏/屏保/无窗口）。
- [ ] 连接状态机（`connStateChanged`）持久可见（非瞬态）。
- [ ] 错误以**顶部红条**呈现 ≥3s + 可手动关闭 + "查看日志"入口。
- [ ] 多设备独立状态（芯片项），`connStateChanged` 携带 `serial`（单设备传空串）。
- [ ] 未填 IP 时"无线连接"禁用并提示（去除 `or "192.168.1.10"` 硬编码）。
- [ ] IP/裁剪 `W:H:X:Y`/数值范围内联校验，非法时阻止启动。
- [ ] wifiOpt 开启时以 **Toast** 提示"无线优化已覆盖手动码率/分辨率"。
- [ ] `tests/test_layering.py` / `test_validation.py` / `test_status_banner.py` 通过。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 基础/专家状态不同步（切层后控件值与 state 错位） | 统一走 `stateChanged` 回填（T4 `BaseTab.apply_state`），切层即触发全量回填；QA 校验切层前后 state 一致 |
| ② 错误红条遮挡参数区 / 不足 3s 即消失 | `StatusBanner` 置于顶部独立条，不覆盖参数；内部 `QTimer` 保活 ≥3s 才可手动关闭；QA 单测定时 |
| ③ 内联校验与启动拦截逻辑耦合易漏 | 校验 widget 暴露 `is_valid()` 聚合方法；`launch()` 前统一查全部 `is_valid()`，任一非法即拦截并聚焦 |
| ④ 多设备 `serial` 传递错乱 | 设备栏芯片项 `currentData()` 存真实 `serial`；`connStateChanged(serial,...)` 透传；去 editable 双触发（T4 已做） |

---

### 4.7 T7 · 布局候选 B 主方案 + 窄屏降级候选 A + 集成联调

#### 阶段目标
落地**候选 B 左右分栏主方案**（窗口 ≥1100px：左参数 / 右命令+日志，命令预览默认展开），并实现**<1100px 自动降级候选 A**（上下布局，命令/日志默认折叠为底部抽屉），最后完成**全链路集成联调**（启动/停止/无线连接状态机/预设加载/设备刷新/错误横幅均通过）（满足 P0-4、决策 #1/#7）。

#### 关键步骤（有序、可操作）
1. 布局改 `ui/main_window.py`：≥1100px 时左右分栏（左：设备栏 + 基础/专家 + 参数；右：命令预览 + 实时日志常驻侧栏，命令预览默认展开）。
2. 响应式降级：监听 `resizeEvent`，**<1100px 自动切换候选 A**（上下布局，命令/日志默认折叠为底部抽屉，点击展开）。
3. 可能调整 `ui/command_panel.py` / `ui/log_panel.py` 作为可折叠容器（支持"常驻侧栏"与"底部抽屉"两种宿主）。
4. 保留现有无边框自定义标题栏（`TitleBar`，T2 已入组件库）。
5. **全链路联调**（手测 + 集成测试）：启动 scrcpy → 停止 → 无线连接状态机（idle→tcpip→connecting→ready/failed）→ 预设加载回填 → 设备刷新异步 → 错误横幅（顶部红条 ≥3s + 查看日志）。
6. 回归核查：旧调用点签名兼容（如 `launcher.build_args`、`core/adb` 函数签名未被破坏）。

#### 所需资源
- 文件：`ui/main_window.py`【左右分栏 + 响应式降级】、可能 `ui/command_panel.py` / `ui/log_panel.py`【容器调整】。
- 依赖：T4（壳）、T5（预设面板）、T6（分层/横幅/校验）。
- 环境：venv + PyQt6 + pytest（建议手测环境有真实 adb 设备更佳，否则以 mock 跑集成）。
- 参考：`ARCHITECTURE.md` 第 2/7 节（布局、1100px 断点）、`PRD.md` 第 5 节候选 A/B 设计稿。

#### 负责人与协同
- **Owner**：寇豆码。
- **Reviewer**：高见远（评审布局 B 结构 + 降级断点 1100px + 容器调整契约）。
- **QA**：严过关（全链路联调用例 + 降级切换用例）。
- **主理人**：齐活林（grep 布局 + 集成跑测 + 双验证收尾）。

#### 交付物
- 文件清单：见"所需资源"文件列。
- 含 tests：补 `tests/test_layout.py`（≥1100px 左右分栏 / <1100px 降级断言）、`tests/test_integration.py`（全链路 6 场景）。
- 阶段交付包：源码 + 接口契约 notes（布局容器契约 / 降级断点常量 `LAYOUT_BREAKPOINT_PX=1100`）。

#### 时间节点
- 前置依赖：`M4(T4完成)`、`M5(T5完成)`、`M6(T6完成)`。
- 里程碑：`M7(T7完成)`（全 7 阶段收官）。
- 建议 effort：**≈ 1 人日**（布局 B + 降级 + 集成联调）。

#### 验收标准（可勾选 checklist）
- [ ] 窗口 ≥1100px 时左右分栏（左参数 / 右命令+日志），命令预览默认展开。
- [ ] **<1100px 自动降级**候选 A（上下布局，命令/日志默认折叠为底部抽屉，点击展开）。
- [ ] 全链路联调通过：启动 / 停止 / 无线连接状态机（5 态）/ 预设加载回填 / 设备刷新（异步）/ 错误横幅（顶部红条 ≥3s + 查看日志）。
- [ ] 保留无边框自定义标题栏。
- [ ] 旧调用点签名兼容（`launcher.build_args`、`core/adb` 未被破坏），回归核查通过。
- [ ] `tests/test_layout.py` / `tests/test_integration.py` 通过；全仓 `pytest` 全绿。
- [ ] 主理人双验证收尾：grep 布局常量 + 跑全仓 pytest。

#### 风险评估及应对措施
| 风险 | 应对 |
|------|------|
| ① 降级断点误判（resize 抖动 / 阈值偏移） | 断点常量统一 `LAYOUT_BREAKPOINT_PX=1100`（写 `signals.py` 或 `theme.py` 注释）；`resizeEvent` 加去抖，避免频繁切换 |
| ② 命令/日志面板在两种布局宿主间状态丢失（折叠态/内容） | 面板作为独立 widget 仅换父容器（`setParent`），内部状态（文本/滚动位置）保留；QA 校验降级前后日志不丢 |
| ③ 集成联调无真实设备，状态机路径难覆盖 | 以 mock `AdbWorker` 注入成功/失败序列跑集成测试；真实设备手测作为补充验证 |
| ④ 旧调用点签名破坏（回归） | T7 收尾做回归核查 grep `build_args(` / `adb.list_devices(` 等调用点签名；主理人双验证 |

---

## 5. 跨阶段知识传递机制（Knowledge Handoff）

### 5.1 阶段交付包（Phase Delivery Package）
每个阶段完成、主理人判定 `IS_PASS=YES` 且 QA 路由 `NoOne` 后，产出一个**阶段交付包** = `代码 + tests/ + 接口契约 notes`，经主理人 **齐活林** 中转给下一阶段 owner（寇豆码）：

| 阶段 | 交付包关键内容 | 下一阶段消费者 |
|------|---------------|----------------|
| T1 | `signals.py` + 共享知识（state 结构/信号签名/枚举） | T2（theme token）、T3（signals/state）、T4–T7 |
| T2 | `widgets.py` + 工厂返回形态/色值引用规范 | T4（6 Tab + 面板）、T5（预设面板）、T6（校验 widget） |
| T3 | `controller.py`/`connection_fsm.py`/`adb_worker.py`/`presets.py` + **public slot 签名表（T4 接入契约）** + tests | T4（视图接线）、T5（预设 slots）、T6（FSM/errorOccurred） |
| T4 | 薄 `MainWindow` + 6 Tab + 3 面板 + **信号连线表 / `BaseTab.apply_state` 回填契约 / 各面板 `set_*` 方法契约** | T5（挂载点）、T6（分层改造）、T7（布局容器） |
| T5 | `preset_panel.py` + 下拉/弹窗→slot 映射 | T7（集成联调） |
| T6 | 分层键分组 + 校验 widget 接口 + 错误/Toast 形态规范 | T7（集成联调） |
| T7 | 布局容器契约 + 降级断点常量 + 全链路集成测试 | （收官，归档） |

### 5.2 三个共享知识沉淀锚点（唯一真源）
1. **`app/signals.py`**：信号类 + 枚举（`ConnState`）+ state 键名（`STATE_KEYS`）**唯一真源**。任何阶段新增/修改信号或 state 键，**先改此处并通知主理人**。
2. **`ui/theme.py`**：颜色（`COLOR_*`）/ QSS（`THEME_QSS`）**唯一真源**。任何新增色值（专家层/横幅/校验色/Toast）**只在 `theme.py` 追加 token**，禁止裸 hex。
3. **state 字典结构**：写在 `app/signals.py` 顶部注释或独立共享知识文档，作为跨文件 state 形状约定（连接/画质/音频/控制/录制/窗口分组 + `preset_name`/`expertMode`；`connState` 不进 state）。

### 5.3 门禁规则（硬约束）
> **前序阶段未 `IS_PASS=YES` / QA 未 `NoOne` 前，不得启动下一阶段。**

主理人 齐活林 在解锁 `M{n+1}` 前，必须确认：① 上一阶段 `IS_PASS=YES`；② QA 路由判定为 `NoOne`（或工程师修复后复测通过）；③ 阶段交付包已中转归档。

---

## 6. 进度追踪机制（Progress Tracking）

### 6.1 任务看板状态机
由主理人 齐活林 维护，每阶段一个看板卡，状态流转：

```mermaid
stateDiagram-v2
    [*] --> pending: 阶段排队
    pending --> in_progress: Owner 认领开工
    in_progress --> review: 工程师 IS_PASS + QA 路由
    review --> in_progress: 路由回工程师(源码bug)/QA自修(测试bug)，≤2轮
    review --> done: QA=NoOne 且 IS_PASS=YES
    done --> [*]: 解锁下一里程碑 M{n+1}
```

状态含义：
- `pending`：依赖未满足，等待解锁。
- `in_progress`：Owner（寇豆码）按本 SOP 关键步骤施工中。
- `review`：工程师提交 `IS_PASS: YES/NO` + QA 路由判定（Engineer/QA/NoOne）。
- `done`：主理人确认双验证通过，阶段交付包归档，里程碑达成。

### 6.2 里程碑门禁
| 里程碑 | 解锁条件（前置 T 完成） | 解锁的下一阶段 |
|--------|------------------------|----------------|
| M1 | T1 done | T2、T3 |
| M2 | T2 done | T4（与 M3 同需） |
| M3 | T3 done | T4、T5 |
| M4 | T4 done | T5（与 M3 同）、T6、T7 |
| M5 | T5 done | T7（与 M4/M6 同） |
| M6 | T6 done | T7 |
| M7 | T7 done | （收官，全链路验收） |

> 依赖图（DAG）：`T1 → {T2, T3}`；`T2 → T4`；`T3 → {T4, T5}`；`T4 → {T5, T6, T7}`；`T5 → T7`；`T6 → T7`。T4 需 M2∩M3；T7 需 M4∩M5∩M6。

### 6.3 双验证规则（主理人执行，杜绝"假完成"）
历史踩坑：曾出现"声称完成但 grep 无符号 / pytest 未跑"。故每阶段 `done` 前，主理人必须执行**双验证**：
1. **grep 关键符号**：按阶段验收要点 grep（如 T3 grep `subprocess.run` 仅命中 `core/adb.py` 经 worker；T4 grep `QProcess`/`adb\.`/`subprocess` 在 `MainWindow` 为 0；T7 grep `LAYOUT_BREAKPOINT_PX`）。
2. **跑 pytest**：`python -m pytest -q` 全绿（含该阶段新增 + 历史 tests，如 `test_adb.py` 不被破坏）。

双验证任一不通过 → 状态退回 `in_progress`，Owner 修复后重新 `review`。

---

## 7. 质量关卡（Quality Gates）

### 7.1 工程师 IS_PASS 审查
每阶段结束，Owner（寇豆码）做**全局一致性审查**，输出 `IS_PASS: YES/NO`：
- 检查：本阶段文件是否齐（交付物清单）、是否违反总体原则（如硬编码色值/UI 线程阻塞/上帝类行数）、与上游契约（T1 signals / T3 slot 签名 / T4 回填契约）是否一致。
- 若 `NO`：列出缺口，退回 `in_progress` 修复；**每阶段最多 2 轮修复**（第 2 轮仍 `NO` 则升级主理人协调/架构师介入）。

### 7.2 QA 每轮路由判定（智能路由，最多 2 轮）
QA 严过关 每轮对缺陷做路由判定：
| 缺陷类型 | 路由 | 动作 |
|----------|------|------|
| 源码 bug（逻辑/接口错） | → Engineer | 回工程师修复，下一轮复测 |
| 测试 bug（用例错/断言错/mock 错） | → QA 自修 | QA 自行修正测试，复测 |
| 全过（无缺陷） | → NoOne | 路由结束，阶段可 `done` |

> 最多 2 轮：若 2 轮后仍 `→ Engineer` 未收敛，主理人介入仲裁（可能是契约歧义 → 唤产品经理 许清楚 澄清，或架构师 高见远 重审契约）。

### 7.3 回归风险核查
每阶段（尤其 T3/T6/T7）收尾做**旧调用点签名兼容**核查：
- grep 关键调用点（`launcher.build_args(`、`core/adb.list_devices/tcpip/connect/usb(`、`presets.save/load(`）签名未被破坏。
- 旧 `main_window.py` 既有行为（日志着色、绿点 fps/码率）在重构后保留（T4/T7 验证）。
- `tests/test_adb.py`（既有）在每轮 `pytest` 中不被破坏。

---

## 8. T1→T7 衔接保障（依赖与交接表）

下表列出**每阶段的上游交付物、下游消费者、交接检查点**，确保"接口即契约、交接即验收"。

| 阶段 | 上游交付物（来自） | 下游消费者 | 交接检查点（契约锚点） |
|------|-------------------|-----------|------------------------|
| T1 | （无，起点） | T2/T3/T4–T7 | `app/signals.py` 8 信号签名 + `STATE_KEYS` + `ConnState` 五态 = **全局契约真源** |
| T2 | `ui/theme.py` token（既存） | T4/T5/T6 | 工厂返回"控件 + key"形态；全文件零裸 hex = **构件契约** |
| T3 | T1 signals/state | T4/T5/T6 | **`AppController` public slot 签名表**（set_value/refresh_devices/connect_wireless/back_to_usb/launch/stop/load_preset/...）= **T4 接入契约**；`ConnState` 迁移 emit = T6 状态机接 `errorOccurred` 基础 |
| T4 | T2 widgets、T3 controller | T5/T6/T7 | `BaseTab.apply_state(state)` 回填契约；各面板 `set_*(...)` 方法契约；`MainWindow._wire_signals` 信号连线表 = **T5/T6/T7 挂载契约** |
| T5 | T3 PresetManager slots、T4 面板挂载点 | T7 | 下拉/弹窗 → controller slot 映射；`stateChanged` 全量回填路径 = T7 集成联调前置 |
| T6 | T4 壳+Tab+设备栏、T1 signals、T3 FSM | T7 | 基础/专家键分组（`expertMode`）；校验 widget `is_valid()` 聚合；错误/Toast 形态规范 = T7 集成联调场景覆盖 |
| T7 | T4 壳、T5 预设面板、T6 分层/横幅/校验 | （收官） | 布局容器契约；降级断点常量 `LAYOUT_BREAKPOINT_PX=1100`；全链路 6 场景集成测试 |

### 8.1 关键契约锁（不可在未对齐前开工）
- **T4 开工锁**：必须已拿到 T3 的 `AppController` public slot 签名表 + T1 的 8 信号签名，二者任一未定稿则 T4 不得开工（避免"猜接口"返工）。
- **T6 分层锁**：必须已明确基础/专家键分组（来自 T1 `STATE_KEYS` + 决策 #2），否则分层归属无据。
- **T7 降级锁**：必须已定义 `LAYOUT_BREAKPOINT_PX=1100`（决策 #1），否则断点歧义。

### 8.2 依赖与里程碑总览（Mermaid）
```mermaid
graph TD
    T1[T1 基础设施/契约] --> T2[T2 widgets]
    T1 --> T3[T3 逻辑层核心]
    T2 --> T4[T4 视图拆分]
    T3 --> T4
    T3 --> T5[T5 预设交互]
    T4 --> T5
    T4 --> T6[T6 基础专家/状态/校验]
    T4 --> T7[T7 布局B/降级/联调]
    T5 --> T7
    T6 --> T7

    M1[M1:T1] --> M2[M2:T2]
    M1 --> M3[M3:T3]
    M2 --> M4[M4:T4]
    M3 --> M4
    M3 --> M5[M5:T5]
    M4 --> M5
    M4 --> M6[M6:T6]
    M4 --> M7[M7:T7]
    M5 --> M7
    M6 --> M7
```

---

## 附录 A · 角色–阶段职责速查（精简矩阵）

| 阶段 | Owner | Reviewer | QA | 主理人双验证要点 |
|------|-------|----------|-----|------------------|
| T1 | 寇豆码 | 高见远 | 严过关 | grep 信号名/state 键一致 + 导入 |
| T2 | 寇豆码 | 高见远 | 严过关 | grep 裸 hex=0 + 无 `app.` import |
| T3 | 寇豆码 | 高见远 | 严过关 | grep UI 线程无同步 subprocess + pytest 全绿 |
| T4 | 寇豆码 | 高见远 | 严过关 | grep 禁用调用=0 + 行数≤250 + pytest |
| T5 | 寇豆码 | 高见远 | 严过关 | grep 信号→slot 命名一致 + pytest |
| T6 | 寇豆码 | 高见远 | 严过关 | grep 错误/Toast 形态 + 分层 state + pytest |
| T7 | 寇豆码 | 高见远 | 严过关 | grep 布局常量 + 全仓 pytest 收尾 |

## 附录 B · effort 估算汇总（语义里程碑，无日历日期）

| 阶段 | 建议 effort | 解锁里程碑 | 关键依赖 |
|------|------------|-----------|----------|
| T1 | ≈ 0.5 人日 | M1 | 无 |
| T2 | ≈ 1 人日 | M2 | M1 |
| T3 | ≈ 2 人日 | M3 | M1 |
| T4 | ≈ 2 人日 | M4 | M2 ∩ M3 |
| T5 | ≈ 0.5 人日 | M5 | M3 ∩ M4 |
| T6 | ≈ 1.5 人日 | M6 | M4 |
| T7 | ≈ 1 人日 | M7 | M4 ∩ M5 ∩ M6 |
| **合计** | **≈ 8.5 人日**（不含评审/QA 轮次缓冲，实际 elapsed 视并行与返工） | — | — |

> 说明：effort 为单角色（工程师）纯编码估算；架构师评审、QA 测试轮次、主理人双验证时间另计。T3 为逻辑核心最重，T4 为视图拆分最易超行数红线，二者建议优先排期并预留评审缓冲。

---

*合规声明：本 SOP 为纯治理/管控文档，**未创建/编辑任何源文件**，仅基于 `ARCHITECTURE.md`（T1–T7 定稿）、`PRD.md`、`docs/PROJECT_IMPLEMENTATION_PLAN.md` 实证给出落地总蓝图与管控框架。所有 Mermaid 图（状态机/依赖图）可直接粘贴至支持 Mermaid 的文档/看板渲染。*
