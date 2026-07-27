# scrcpy GUI 优化实现计划（基于本机技能组合）

> 目标：用本机 22 个技能中相关的一部分，按"设计基准 → 方案②实现 → 动效增强 → 视觉资源 → 打包沉淀"的顺序，把现有 PyQt6 启动器打磨成生产可用的桌面程序。
> 配套参考：`redesign-preview.html`（方案②高保真稿）、`README.md`（项目说明）、`PLAN.md`（初版功能映射）。

---

## 0. 当前状态（已完成）
- ✅ PyQt6 桌面程序骨架：`main.py` + `ui/main_window.py` + `core/{adb,launcher,presets}.py`
- ✅ 6 标签页（连接/显示/音频/控制/录制/窗口）+ 实时命令预览 + 预设保存/加载
- ✅ 无线连接工作流（`adb tcpip` + `adb connect` + 切回 USB）
- ✅ PyInstaller 单文件打包：`dist/scrcpy-gui.exe`（已验证可运行）
- ✅ `README.md` 已含打包章节
- 🔲 **方案②未实现**：`launcher.launch()` 仍用 `subprocess.Popen(..., creationflags=0x10)`（独立控制台窗口），GUI 看不到 scrcpy 日志
- 🔲 Ardot 连接器在本环境未连接（`NO_ADAPTER`），画布设计稿暂缺

## 0.1 前置条件
- [ ] 在 WorkBuddy 设置中启用并连接 **Ardot 连接器**（否则 Phase 1 画布稿无法生成，可改用 `redesign-preview.html` 作临时基准）
- [ ] 确认 PyInstaller/PyQt6 venv 可用（已装在隔离 venv，路径 `C:/Users/Administrator/.workbuddy/binaries/python/envs/default`）

---

## Phase 1 — 设计基准（Design Baseline）
**用到的技能**：`ardot-ui-design`（主）、`ardot-design-core`（支撑）、`emil-design-eng`、`apple-design`

| 项 | 内容 |
|---|---|
| 目标 | 产出统一的布局/间距/配色/微交互规范，作为 PyQt 实现的视觉基准 |
| 动作 | 1. `/ardot-ui-design` 出重构稿（含日志面板、状态栏、停止按钮排布）<br>2. 读 `emil-design-eng` 准则：按钮 hover、面板滚动、状态栏过渡的"无形细节"<br>3. 读 `apple-design` 流体动效原则，定动效基调（惯性/弹簧） |
| 交付物 | `design-spec.md`（从画布稿提炼的 PyQt 实现规范）或 `redesign-preview.html` 转正 |
| 验收 | 所有标签页控件尺寸/间距/配色有统一依据；方案②三要素（日志面板、状态栏、停止按钮）位置明确 |

> 若 Ardot 仍不可连：以现有 `redesign-preview.html` 为视觉基准，直接进入 Phase 2。

---

## Phase 2 — 实现方案②：日志捕获（核心）
**用到的技能**：无（纯代码，但受 Phase 1 规范约束）

| 项 | 内容 |
|---|---|
| 目标 | 把启动方式从 `subprocess + 新控制台` 改为 `QProcess + 信号槽`，让 GUI 实时看见 scrcpy 日志 |
| 代码改动 | `core/launcher.py`：新增 `launch_qprocess(args, scrcpy_path)` —— `QProcess` + `MergedChannels`，**不传** `CREATE_NEW_CONSOLE`<br>`ui/main_window.py`：<br>① 命令预览下方加只读 `QPlainTextEdit` 日志面板（等宽字体、自动滚底、裁剪到 ~1000 行）<br>② `on_launch` 改用 `launch_qprocess`，接 `readyReadStandardOutput` / `finished` / `errorOccurred`<br>③ 回调把最新行同步到状态栏；加"停止 ■"按钮调 `proc.kill()`<br>④ `closeEvent` 里 kill 残留进程，防孤儿 |
| 交付物 | 可运行的带日志面板程序；`redesign-preview.html` 行为对齐 |
| 验收 | 点"启动"后日志面板实时滚出 scrcpy 输出（含 WARN/ERROR 着色）；状态栏显示最新行；点"停止"立即断连；GUI 关闭无残留进程 |

> ✅ **状态：已完成（2026-07-22）**。已落地：`core/launcher.py` 新增 `launch_qprocess()`（`QProcess`+`MergedChannels`，不再开独立控制台）；`ui/main_window.py` 加了只读日志面板、运行状态指示灯、清空按钮、"停止 ■"按钮（调 `proc.kill()`）、`_on_log/_on_finished/_on_error` 信号回调、`_log_line` 行裁剪、状态栏同步、`closeEvent` 杀残留进程。已 `py_compile` 通过并重新打包为 `dist/scrcpy-gui.exe`。

---

## Phase 3 — 动效增强（Motion）
**用到的技能**：`find-animation-opportunities` → `improve-animations` → `review-animations` + `animation-vocabulary`

| 项 | 内容 |
|---|---|
| 目标 | 让界面有呼吸感、反馈清晰，且性能安全 |
| 动作 | 1. `find-animation-opportunities` 扫描 `ui/main_window.py`，列出动效点（标签页切换淡入、日志入场、启动按钮 loading、状态栏过渡）<br>2. `improve-animations` 产出优先级修复计划<br>3. 实现时用 `animation-vocabulary` 统一术语（spring / ease-out / stagger）<br>4. `review-animations` 审查：防主线程卡顿、尊重"减少动效"系统设置 |
| 交付物 | 动效实现 diff + 审查报告 |
| 验收 | 关键交互有动效反馈；`review-animations` 无 P0/P1 问题；长日志滚动不掉帧 |

---

## Phase 4 — 视觉资源（Assets）
**用到的技能**：`buddy-multimodal-generation`

| 项 | 内容 |
|---|---|
| 目标 | 生成应用图标、启动图、可选 3D logo |
| 动作 | 用文/图生 3D + 图片特效模板产出图标（建议 256×256 PNG）+ 启动闪屏；替换 PyQt 窗口图标（`setWindowIcon`） |
| 交付物 | `assets/icon.png`、`assets/splash.*`；打包时 `--add-data` 进去 |
| 验收 | exe 窗口显示自定义图标；无拉伸/模糊 |

---

## Phase 5 — 打包与发布（Package & Share）
**用到的技能**：`cloudstudio-deploy`（仅文档/Web 预览）

| 项 | 内容 |
|---|---|
| 目标 | 重新打包含方案②+动效+图标的单文件 exe；可选把 HTML 文档站发云端 |
| 动作 | 1. 更新 `build_exe.py`：加入 `assets/` 的 `--add-data`；确认 `frozen` 定位逻辑覆盖新资源<br>2. 跑 `python build_exe.py` 重建 `dist/scrcpy-gui.exe`<br>3. （可选）`/cloudstudio-deploy` 把含 `index.html` 的文档目录部署预览 |
| 交付物 | 新版 `dist/scrcpy-gui.exe`；（可选）云端文档 URL |
| 验收 | 新 exe 双击即用、日志面板正常、图标生效；`py_compile` + 启动冒烟通过 |

---

## Phase 6 — 沉淀复用（Reuse）
**用到的技能**：`skill-creator`（主）、`expert-manager`、`marketplace-skill-installer`

| 项 | 内容 |
|---|---|
| 目标 | 把整套流程变成可复用资产，并查漏补缺 |
| 动作 | 1. `/skill-creator` 存成 `scrcpy-gui-builder` skill（规划→原型→本地实现→打包→方案②）<br>2. （可选）`/expert-manager` 封装成"scrcpy GUI 开发专家"包<br>3. `/marketplace-skill-installer` 搜更对口的 PyQt/桌面/打包技能，补缺 |
| 交付物 | 用户级 skill `scrcpy-gui-builder`；专家包（可选） |
| 验收 | 新会话直接调用 skill 可复现本流程 |

---

## 里程碑与优先级
1. **P0（立即做）**：Phase 2 方案② —— 解决"看不见日志"的硬伤，价值最高
2. **P1**：Phase 1 设计基准 + Phase 3 动效（体验质感）
3. **P2**：Phase 4 图标 + Phase 5 重新打包
4. **P3**：Phase 6 沉淀（长期复用）

## 风险与备注
- Ardot 系列（Phase 1 画布稿）依赖连接器；不可连时以 `redesign-preview.html` 为临时基准，不阻塞后续。
- 金融类 4 技能（neodata-financial-search / wb-finance-skill / westock-data / westock-tool）与本项目无关，跳过。
- 动效务必在 `review-animations` 后合入，避免主线程卡顿影响 scrcpy 实时日志滚动。

## 下一步即时动作
按 P0 执行 Phase 2：改 `launcher.py` + `main_window.py` 实现 QProcess 日志捕获，然后用 `build_exe.py` 重新打包验证。
