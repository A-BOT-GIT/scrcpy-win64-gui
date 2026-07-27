# GUI 端到端测试计划（经 AppController 的完整链路）

> 本文是 `docs/real-device-test-plan.md` 的**补充与升级**，专门补齐其盲区：
> 原计划的 `config_walker.py` 直拉 `scrcpy.exe`、**绕过 `AppController`**，导致
> 「退出原因误报崩溃」「errorOccurred 红条内容」这类 **GUI 呈现层 bug 不在测试路径上**
> （真实案例：2026-07-25 选 AV1 → scrcpy 退出码 2 被误写成「进程崩溃（被系统/连接层杀死）」，
> 旧测试标成 `ERROR / rc=2` 即 PASS，无人查 GUI 会显示什么）。
>
> **本计划的核心原则**：所有功能 / 配置组合都**经 `AppController.launch()` 完整链路**
> （含 `MainWindow` + `StatusBanner` 呈现），失败场景必须断言 **GUI 呈现层**，而不是只看 scrcpy 进程。

---

## 0. 盲区复盘（为什么需要这份计划）

| 层 | 现状 | 盲区 |
|---|---|---|
| 配置遍历 | `config_walker.py` 直 `subprocess.Popen([scrcpy]+args)` | **不经过 `AppController`** → `_exit_reason` / `errorOccurred` 路径未覆盖 |
| 断言维度 | walker 只判 `rc` / 日志有无 ERROR 关键词 | **无一条断言 GUI 文案 / 红条内容 / 运行态** |
| 单元测试 | `test_controller_logging.py` 调内部方法（`ctrl._on_proc_finished(2, CrashExit)`） | 直接调内部方法、**不经 `launch()` 真实信号链路**，且**不验证 `StatusBanner` 红条可见性/文本** |
| 真机验收 | `test_real_device.py` 断言进程存活 / adb Oracle | 未断言「失败时 GUI 红条 + 退出原因 + 安全态」 |

**结论**：失败 / 报错场景的测试必须**经 `AppController` 走完整链路**（含 `errorOccurred` 红条断言），而非只直调 `scrcpy.exe`。

---

## 1. 核心原则（硬约束）

1. **一切组合走控制器**：任何「配置 → 启动 → 断言」用例，统一通过
   `controller.set_state(...)` → `controller.launch()` 触发，禁止在用例里 `subprocess.Popen(scrcpy)`。
2. **失败必须断言呈现层**：非 0 退出 / 进程错误 / 拦截场景，至少断言：
   - `errorOccurred` 信号（标题 + 详情文本）；
   - `StatusBanner` 红条**可见**且文本匹配；
   - `runStateChanged(False, ...)` 已发（运行态回到「已停止」安全态）；
   - `stop_btn` 禁用、`launch_btn` 可用、设备栏连接/一键投屏可用（见 `test_run_state_real_device.py` 契约）；
   - 日志面板含 `[SCRCPY]` ERROR 原文；`logs/session_*.log` 落盘含「退出 码=… 原因=…」。
3. **成功必须断言运行态**：进程存活 ≥3s 期间 `runStateChanged(True, ...)` 已发、无红条；停止后回安全态。
4. **离线与真机共用同一驱动**：离线用 `FakeProc` 注入（可脚本化退出码/输出），真机用真实 `launch_qprocess`，**断言代码完全相同**，只换"进程来源"。

---

## 2. 测试三层结构（修订）

| 层 | 名称 | 设备 | 进程来源 | 内容 | 现状/动作 |
|---|---|---|---|---|---|
| L0 | 离线单元 | 否 | — | `build_args` 配置矩阵、FSM、preset | **保留**（`test_build_args_matrix.py` 等） |
| **L1** | **离线 GUI 集成** | 否 | **`FakeProc`** | 真实 `AppController`+`MainWindow`(offscreen) 经 `launch()` 驱动，断言红条/退出原因/安全态 | **新增（本文重点）** |
| **L2** | **真机 GUI 端到端** | **是** | **真实 scrcpy** | 真实 `AppController`+`MainWindow`+设备，逐配置断言 GUI 呈现 | **改造**（原 walker 直拉，改为经控制器） |

> `test_controller_logging.py` 中直接调内部方法的用例**保留作为快速单测**，但本计划要求
> 新增 **L1 经 `launch()` 完整信号链路** 的用例，覆盖同样的语义且不绕过 UI。

---

## 3. GUI 失败场景矩阵（最关键补充）

> 每个 case 经 `controller.launch()` 真实触发；断言见 §1.2。
> 退出语义以 `_exit_reason`（controller.py:48）与 `_on_proc_finished`（controller.py:464）为准。

| 编号 | 场景 | 构造方式（state / 注入） | 期望退出 | GUI 断言要点 |
|---|---|---|---|---|
| **F1** | 设备不支持所选编码（AV1） | `vcodec="av1"`（设备无 AV1 编码器） | rc=2 | 红条标题=`启动失败`；详情含 `Could not create default video encoder for av1`；运行态回安全态 |
| **F2** | 设备不支持 HEVC（按设备能力） | `vcodec="h265"`（仅 AVC 设备） | rc=2 | 同 F1（标题=`启动失败`，详情含 scrcpy 原文） |
| **F3** | 无效参数 / 不支持的编码名 | 预设或 CSV 注入非法 `--video-codec=xxx` | rc=1 | 红条标题=`启动失败`；退出原因=`启动失败：参数无效…` |
| **F4** | 多设备在线、未选设备启动 | 2 设备在线、`state["device"]=""` | 不拉起 | **拦截**：`errorOccurred("启动失败","请先选择设备")`；`_proc is None`；无 scrcpy 进程 |
| **F5** | 进程级错误（`errorOccurred` 信号） | `FakeProc` 触发 `errorOccurred(Crashed)` | — | 记 `PROC-ERR` 日志；**不误报**「被系统/连接层杀死」为红条崩溃；落盘 |
| **F6** | 未知退出码（非 0/1/2） | `FakeProc` 退出码 9 | rc=9 | 红条标题=`scrcpy 异常退出`；退出原因=`进程被异常终止…` |
| **F7** | 运行中断开（设备掉线） | 真机运行期拔线 / `FakeProc` 退出码 0 + 含 `WARN: Device disconnected` | rc=0 | **无红条**；日志含 `WARN: Device disconnected`；session 落盘含「正常退出（设备断开…）」；运行态回安全态 |
| **F8** | 启动即失败（无法拉起进程） | `launch_qprocess` 返回 `None` / 抛异常 | — | 红条=`启动失败：无法拉起 scrcpy 进程`；不崩溃窗口 |

**F 矩阵通用断言清单（每个失败 case 必过）**：
```
errs[] (errorOccurred 捕获) 非空
banner.isVisible() == True
banner.title() / banner.detail() 匹配上表
runStateChanged 收到 (False, ...)  — 回到「已停止」
stop_btn.isEnabled() == False
launch_btn.isEnabled() == True
device_bar 连接/一键投屏 isEnabled() == True
logLine 面板含 "[SCRCPY]" + "ERROR" 原文
logs/session_*.log 含 "退出 码=N 状态=… 原因=…"
```

---

## 4. 配置遍历矩阵（GUI 层，经控制器）

对 `app.signals.STATE_KEYS` 每个键、每个取值（来源 `device_probe.CONFIG_OPTIONS`），
用 **L1（离线 FakeProc）覆盖全部可脚本化取值** + **L2（真机）覆盖设备可达项**：

- **成功取值**（设备/编码支持）：经 `launch()` → 进程「存活 ≥3s」模拟 → `runStateChanged(True)` → 无红条 → 停止 → 回安全态。
- **失败取值**（AV1/HEVC 不支持、非法参数）：归入 §3 F 矩阵断言。
- **Oracle（真机 L2）**：进程存活用 `scrcpy_running()`；窗口/录制/showTouches/turnOff 等沿用 `device_probe` 的 adb Oracle（见 `real-device-test-plan.md` §3.2），但**断言目标从「scrcpy 进程」改为「GUI 呈现 + Oracle 双确认」**。

**组合爆炸处理**（沿用原计划 §3.3）：布尔开关 pairwise；枚举逐值；单功能用例（C1–C6 / P1–P6）逐个精确断言。

---

## 5. 改造 `config_walker` 为「经控制器」

现状 `config_walker.py:114` 直 `subprocess.Popen`。两种改造路线（选其一，**建议 A**）：

### 路线 A（推荐）：包装成 pytest 用例，统一门禁
- 新增 `tests/real_device/test_gui_config_matrix.py`，`@pytest.mark.real_device` + `@pytest.mark.gui`。
- 每 case：`controller.set_state(state)` → `monkeypatch launch_qprocess` 指向真实启动（真机）或 `FakeProc`（离线基线）→ `controller.launch()` → 收集 `errorOccurred` / `runStateChanged` / 日志 → 断言。
- 离线基线：新增 `tests/test_gui_config_matrix_offline.py`，用 `FakeProc` 跑**全部** `STATE_KEYS` 取值（不依赖设备），保证「每配置都过控制器链路」的 CI 门禁。
- 原 `config_walker.py` **保留**为「scrcpy 进程层基线」（与 GUI 层对照，捕捉纯参数 bug 如 B1/B2），但不在 GUI 断言链路上。

### 路线 B：保留独立脚本，内部改调控制器
- `config_walker.py` 内用 `QApplication` + `AppController` 驱动 `launch()`，记录 GUI 信号而非只看 rc。
- 缺点：脱离 pytest 门禁，难做断言聚合。

---

## 6. 关键测试脚手架

### 6.1 `FakeProc`（统一进程抽象，模拟 `core.launcher._SubprocessProc`）
`controller` 经 `launch_qprocess` 拿到的对象是 `_SubprocessProc`，接口契约见 `core/launcher.py`。
`FakeProc` 必须实现：
```python
class FakeProc:
    finished = pyqtSignal(int, QProcess.ExitStatus)   # 退出码 + 状态
    errorOccurred = pyqtSignal(QProcess.ProcessError)  # 进程错误
    readyReadStandardOutput = pyqtSignal()
    def __init__(self, out_lines, exit_code, exit_status, proc_err=None, chunked=True): ...
    def readAllStandardOutput(self) -> bytes: ...      # 返回累积 stdout（块缓冲：首读为空，finished 前一次性刷出）
    def state(self) -> QProcess.ProcessState: ...
    def kill(self): ...                                # 触发 finished(exit_code, status)
    def terminate(self): ...
```
- **块缓冲模拟**：`out_lines` 在 `kill/terminate` 前 `readAllStandardOutput()` 返回空，触发 `finished` 后返回全文（复现「运行期不 flush、退出才刷出」→ 验证 `_on_proc_finished` drain 逻辑）。
- 后台线程喂 `readyReadStandardOutput`，模拟真实 scrcpy 流式输出。

### 6.2 `conftest.py` 新增夹具
- `gui_app`：offscreen `QApplication` + 真实 `AppController` + 真实 `MainWindow`（`QT_QPA_PLATFORM=offscreen`）。
- `fake_launch`：monkeypatch `core.launcher.launch_qprocess` → 返回 `FakeProc`（按 parametrize 的退出码/输出）。
- `status_banner`：从 `MainWindow` 取出 `StatusBanner` 引用，供断言可见性/文本。
- `real_device`（已存在）：真机门控，无设备 `pytest.skip`。

### 6.3 断言辅助
- `collect_error_occurs(ctrl)` → 列表收集 `(title, detail)`。
- `banner_text(mw)` → `(title, detail, visible)`。
- `safe_state(mw)` → `(stop_enabled, launch_enabled, connect_enabled, auto_enabled)`。

---

## 7. 现有用例升级清单

| 文件 | 现状 | 升级动作 |
|---|---|---|
| `test_controller_logging.py` | 直调 `_on_proc_finished` | **保留**；新增 `test_launch_full_chain_*` 经 `launch()` 触发（§3 F1/F6/F7） |
| `test_real_device.py` | 断言进程/adb Oracle | 升级：每 case 增加「`errorOccurred` 红条 + 退出原因 + 安全态」断言 |
| `test_run_state_real_device.py` | 运行态契约（好） | 保留并扩展：增加「失败后运行态回安全态」case |
| `test_stop_button.py` | 真实停止 | 保留；补「停止后无残留红条」 |
| `config_walker.py` | 直拉 scrcpy | 按 §5 路线 A 抽出 GUI 矩阵用例；本身保留为进程层基线 |

---

## 8. 执行与门禁

```bash
# L0 离线单元（必过）
python -m pytest -q

# 新增 L1 离线 GUI 集成（必过，CI 门禁，不依赖设备）
python -m pytest tests/test_gui_config_matrix_offline.py tests/test_controller_logging.py -q

# L2 真机 GUI 端到端（设备到场后必过，否则 skip）
python -m pytest tests/real_device -m gui -q --html=report.html
```

- **门禁**：L0/L1 离线 **0 失败**；L2 真机设备在场时 **0 失败**，未在场 skip（不计失败）。
- **覆盖率目标**：GUI 呈现层（退出原因文案 + 红条 + 安全态）**100%** 覆盖所有失败语义（F1–F8）；配置遍历每取值至少经一次 `launch()`。

---

## 9. 边界与失败处理

1. **offscreen 无窗口**：`StatusBanner` 在 offscreen 下仍实例化、信号仍可断言；窗口坐标/标题 Oracle 降级为「进程存活 + 红条信号」。
2. **`FakeProc` 块缓冲**：必须模拟「运行期空、退出刷出」，否则 `_on_proc_finished` drain 逻辑测不到（正是 F7 诊断断流的关键）。
3. **adb worker 子线程**：`AppController` 持有 `AdbWorker`+`QThread`，用例 `finally` 必须 `ctrl.shutdown()` 退出线程，避免泄漏。
4. **多设备拦截（F4）**：`launch()` 前 `device` 为空且多设备在线 → 应 `errorOccurred` 拦截、不调 `launch_qprocess`；用例需 mock `devicesChanged` 返回多设备。
5. **真实设备副作用**：`turnOff`/`powerOff` 仍标记 `SKIP_SAFE`（沿用原计划 §7.4），不自动拉起。
6. **Android 版本门槛**：音频 11+、副屏 10+；低于门槛的功能用例 `skipif`（`ro.build.version.sdk`）。

---

## 10. 验收标准

- [ ] 所有 `STATE_KEYS` 取值（含成功/失败）**至少一次经 `AppController.launch()` 触发**（L1 离线全覆盖，L2 真机覆盖设备可达项）。
- [ ] §3 F1–F8 每个失败场景：红条标题/详情、`StatusBanner` 可见性、运行态回安全态、`stop/launch/设备栏` 可用性、日志面板 SCRCPY ERROR 行、session 落盘退出原因 —— **全部断言通过**。
- [ ] 选 AV1（设备不支持）场景：GUI 显示「启动失败：设备不支持所选编码或配置」+ scrcpy 报错原文，**不再**出现「进程崩溃（被系统/连接层杀死）」。
- [ ] 旧 `config_walker.py` 直拉路径保留为「进程层基线」，与 GUI 层对照，不丢失参数 bug 捕捉能力。
- [ ] 离线 L1 套件可独立 `pytest` 运行，无设备依赖，作为 CI 门禁。

---

## 11. 假设与排除

- **仅 Windows**：`scrcpy.exe` 本机；测试运行于 Windows。
- **不测**：性能基准 / 长稳老化 / 跨平台 / 视觉画面像素级比对（`maxSize`/`crop` 真实画面仍降级为「进程存活 + 日志无错 + 可选 screencap 分辨率比对」）。
- **视觉降级**：窗口坐标/标题在 offscreen 下用信号断言替代窗口枚举。
- **不打包**：按用户约定，本计划只涉及测试代码与计划文档，**不动构建/打包 exe**。

---

## 12. 交付物

- `docs/gui-test-plan.md`（本计划）
- `tests/test_gui_config_matrix_offline.py`（新增，L1 离线 GUI 集成，FakeProc 驱动全部配置）
- `tests/real_device/test_gui_config_matrix.py`（新增，L2 真机 GUI 端到端，经控制器）
- `tests/conftest.py`（升级：`gui_app` / `fake_launch` / `status_banner` 夹具）
- `tests/real_device/test_real_device.py`（升级：增加 GUI 呈现层断言）
- `tests/controller_logging.py`（升级：`test_launch_full_chain_*` 经 `launch()`）
- `tests/real_device/config_walker.py`（保留为进程层基线，不改逻辑）

---

## 13. 实施顺序建议（待用户授权后执行）

1. 先写 `FakeProc` + `conftest` 夹具（§6），打通 L1 驱动骨架。
2. 写 `test_gui_config_matrix_offline.py` 覆盖 F1–F8 + 成功遍历（§3/§4），CI 门禁。
3. 升级 `test_controller_logging.py` 加 `test_launch_full_chain_*`。
4. 升级 `test_real_device.py` 增加 GUI 呈现层断言（§7）。
5. 真机连接后跑 `tests/real_device -m gui` 验收。
6. 运行态契约（`test_run_state_real_device.py`）补「失败后安全态」case。
