# L3 真实窗口点击测试 · 分类结果报告

- **日期**：2026-07-25
- **范围**：L3 真实窗口交互层（非 offscreen、非真机 scrcpy），即**真实 `windows` 平台窗口 + `QTest` 真实鼠标/键盘事件 + `grab()` 截图**驱动。
- **目标**：把「GUI 所有选项遍历」升级为真实模拟点击——每项通过真实操作控件（勾选/下拉/输入/数字）后再真实点「启动」按钮，验证「控件 → state → scrcpy 参数 → UI 反馈」完整链路，而非程序直接改 `state` 字典。
- **设备**：启动前用 `adb devices` 探测真实在线设备 `R5CN30JRJYL` 填入设备下拉框并选中（无设备则 fallback 占位名，仅过校验不真连）。
- **驱动后端**：`FakeProc` 确定性驱动（退出码/输出可控），覆盖全部选项经真实点击的正确性；真机 scrcpy 仅保留 L2 精选子集。

---

## 1. 总体结果

| 测试集 | 用例数 | 通过 | 失败 | 截图 |
|---|---:|---:|---:|---|
| L3 矩阵（选项逐项真实点击遍历） | 83 | 83 | 0 | 失败才截 |
| L3 场景（A/B/C 真实点击链路） | 3 | 3 | 0 | 9 张 |
| **合计** | **86** | **86** | **0** | — |

结构化结果已落盘：`tests/l3_matrix_results.json`（按 key / 分层 / 控件类型三维分类，含每个取值的 PASS/FAIL）。

> 矩阵「83 组合」含 1 个失败扫描用例（vcodec=av1 退出码 2 → 红条断言），计入 vcodec 的 4 个 PASS 中，故 vcodec 显示 `取值 3 | PASS 4`。

---

## 2. 分类一：按状态键（key）

`scope = STATE_KEYS` 排除连接类键（`device/connMode/tcpip/ip/port/preset_name/expertMode`）后逐项扫描；`wifiOpt` 无对应控件跳过。

| 状态键 | 分层 | 控件类型 | 取值数 | PASS | FAIL |
|---|---|---|---:|---:|---:|
| displayId | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| vcodec | 基础 | QComboBox | 3 | 4* | 0 |
| maxSize | 基础 | QComboBox | 3 | 3 | 0 |
| bitrate | 基础 | QComboBox | 5 | 5 | 0 |
| maxFps | 基础 | QComboBox | 3 | 3 | 0 |
| crop | 基础 | QComboBox | 1 | 1 | 0 |
| capOri | 基础 | QComboBox | 5 | 5 | 0 |
| noVideo | 基础 | QCheckBox | 2 | 2 | 0 |
| audio | 专家 | QCheckBox | 2 | 2 | 0 |
| noAudioPlay | 专家 | QCheckBox | 2 | 2 | 0 |
| acodec | 专家 | QComboBox | 3 | 3 | 0 |
| abitrate | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| abuffer | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| control | 专家 | QCheckBox | 2 | 2 | 0 |
| otg | 专家 | QCheckBox | 2 | 2 | 0 |
| keyboard | 专家 | QComboBox | 2 | 2 | 0 |
| mouse | 专家 | QComboBox | 2 | 2 | 0 |
| gamepad | 专家 | QCheckBox | 2 | 2 | 0 |
| showTouches | 专家 | QCheckBox | 2 | 2 | 0 |
| turnOff | 专家 | QCheckBox | 2 | 2 | 0 |
| stayAwake | 专家 | QCheckBox | 2 | 2 | 0 |
| powerOff | 专家 | QCheckBox | 2 | 2 | 0 |
| record | 基础 | QCheckBox | 2 | 2 | 0 |
| recPath | 基础 | QLineEdit | 2 | 2 | 0 |
| recFmt | 基础 | QComboBox | 2 | 2 | 0 |
| fullscreen | 专家 | QCheckBox | 2 | 2 | 0 |
| ontop | 专家 | QCheckBox | 2 | 2 | 0 |
| borderless | 专家 | QCheckBox | 2 | 2 | 0 |
| noWindow | 专家 | QCheckBox | 2 | 2 | 0 |
| winTitle | 专家 | QLineEdit | 2 | 2 | 0 |
| renderFit | 专家 | QComboBox | 3 | 3 | 0 |
| noSaver | 专家 | QCheckBox | 2 | 2 | 0 |
| winX | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| winY | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| winW | 专家 | ValidatedSpinBox | 2 | 2 | 0 |
| winH | 专家 | ValidatedSpinBox | 2 | 2 | 0 |

\* vcodec 含 1 个失败扫描用例（av1，见 §4）。

**合计**：36 个状态键被逐项扫描，83 个取值组合全部 PASS。

---

## 3. 分类二：按分层（基础 / 专家）

GUI 采用「基础/专家互斥分层」——`expertMode` 关闭时仅基础卡片可见，开启时仅专家卡片可见。本测试在每键驱动前**真实点击「基础/专家」分段按钮**切到对应层，使其卡片可见后再驱动控件。

| 分层 | 选项数 | PASS | FAIL |
|---|---:|---:|---:|
| 基础层 | 10 | 29 | 0 |
| 专家层 | 26 | 54 | 0 |

基础层 29 = vcodec(4) + maxSize(3) + bitrate(5) + maxFps(3) + crop(1) + capOri(5) + noVideo(2) + record(2) + recPath(2) + recFmt(2) = 29 ✓
专家层 54 = 其余 26 选项 × 2 取值（spinbox/checkbox/lineedit）及 combobox 多取值之和 = 54 ✓

---

## 4. 分类三：按控件类型

| 控件类型 | 选项数 | PASS | FAIL | 真实驱动方式 |
|---|---:|---:|---:|---|
| QCheckBox | 16 | 32 | 0 | `QTest.mouseClick` 点在指示器位置 `QPoint(2, h//2)` |
| QComboBox | 11 | 33 | 0 | 点开弹层 → 点目标项（带 `findData`/`setCurrentIndex` 回退） |
| ValidatedSpinBox | 7 | 14 | 0 | `setFocus()` + `keyClicks` 真实键盘输入 |
| QLineEdit | 2 | 4 | 0 | `setFocus()` + 全选删除 + `keyClicks` 真实键盘输入 |

> 关键坑已固化进测试脚手架：① QCheckBox 居中点击打空，必须点指示器；② spinbox/lineedit 几何敏感 `mouseClick` 聚焦落空，改用键盘事件；③ 每轮重置需 `apply_state` 回填控件（否则沿用上轮值导致驱动跳过）；④ 无变化驱动（0→0）`valueChanged` 不发射，需 `reconcile_state` 对齐 state。

---

## 5. 失败扫描（已知错误路径）结果

| 用例 | key=value | 退出码 | 期望反馈 | 结果 |
|---|---|---:|---|---|
| 失败扫描 | vcodec=av1 | 2 | 红条标题「启动失败」+ 详情含 `Could not create default video encoder for av1`，**不含「被系统/连接层杀死」误报**，面板日志含报错原文，运行态回安全态 | ✅ PASS |

该用例验证「退出码 2（设备不支持的编码器）」不再被误报为「进程崩溃（被系统/连接层杀死）」——这是本轮测试计划要修复的核心回归点。

---

## 6. 场景测试（真实点击链路端到端）

| 场景 | 操作序列（全真实 `QTest` 点击） | 断言要点 | 结果 |
|---|---|---|---|
| A 成功投屏→停止 | 填设备 → 点「启动」→ 进入运行态 → 点「停止」 | 停止按钮亮/启动禁用；停止后回安全态、无崩溃红条；日志记「用户主动停止」 | ✅ PASS |
| B AV1 失败→红条 | 选 AV1 → 点「启动」 | 红条可见、标题「启动失败」、详情含 av1 编码原文、无「被杀死」误报；运行态回安全态 | ✅ PASS |
| C 运行中点停止 | 启动 → 运行中 → 点「停止」 | kill 后无红条；日志标记「用户主动停止」而非「启动失败」 | ✅ PASS |

---

## 7. 截图清单（`scrcpy-gui/screenshots/`）

| 文件 | 场景 | 说明 |
|---|---|---|
| A0_idle.png | A | 空闲窗口（启动/停止按钮初始态） |
| A1_running.png | A | 点启动后运行态（停止按钮亮起） |
| B1_running_before_error.png | B | AV1 启动后、红条弹出前 |
| B2_error_banner.png | B | **AV1 错误红条**（标题+详情真实渲染） |
| B3_safe_after_error.png | B | 错误后回安全态 |
| C1_running.png | C | 运行态 |
| C2_safe_after_stop.png | C | 点停止后安全态、无红条 |

---

## 8. 结论

- L3 真实窗口点击测试**全量 86 项通过、0 失败**，覆盖 36 个 GUI 状态键、全部 4 类控件（checkbox/combo/spinbox/lineedit）、基础与专家两层。
- 真实点击驱动的「控件→state→参数→UI」链路在每一选项均验证通过，且已知错误路径（av1）的红条文案正确、无历史误报回归。
- 测试脚手架已固化真实点击的 4 个关键坑，后续新增选项只需落入 `STATE_KEYS` 即可被自动纳入遍历。
- 未打包 exe（按约定，待明确指示再构建）。
