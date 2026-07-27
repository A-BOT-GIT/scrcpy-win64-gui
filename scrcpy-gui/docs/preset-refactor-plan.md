# 预设模块重构方案计划（Preset Refactor Plan）

> 生成日期：2026-07-23
> 范围：仅 `core/presets.py` + `app/controller.py` 预设接口 + `ui/preset_panel.py`
> 不触碰：`app/`（除预设接口）、`core/launcher.py`、`workers/`、`ui/tabs/*`（字段声明不变，仅消费白名单）

## 0. 背景与问题（来自代码审计）

用户反馈「预设的选择、管理、设置都有很大问题」。审计确认以下根因：

| 环节 | 当前实现 | 问题 |
|------|----------|------|
| 存储 `core/presets.py` | 预设 = 整个 `self.state` 的整本 JSON 快照 | 含 `device`/`ip`/`connMode` 等连接字段；无字段白名单、无校验、无文件名 sanitize、无元数据；模块级函数与 `PresetManager` 类**双套路径**并存，易不一致 |
| 选择 `controller.load_preset` | `self.state = copy.deepcopy(loaded)` **整体替换** | 选预设把你**当前已选设备/IP/连接模式全冲掉**，所有 tab 回填、设备下拉重置（最大痛点） |
| 管理 `PresetManageDialog` | 「新增」把当前整态存盘（连带设备/IP）；「复制」绕过 controller 直写 `presets.save`；删除活动预设后 `state["preset_name"]` 悬空 | 无描述、无字段选择、无清理 |
| 设置 | **整个产品没有设置入口** | 无法配置预设包含哪些字段 |

设计稿 `redesign.html` 预设栏仅「下拉 + 管理按钮」两件套（JS 是 log/toast 桩），未定义行为，导致实现走了「整态存读」这条有问题的路。

## 1. 目标与原则（已与用户对齐）

1. **预设只存参数，不含连接字段**：`connMode` / `device` / `ip` / `port` / `preset_name` / `running` 永不被预设覆盖或保存。切换预设不打断当前连接。
2. **每个预设可配置包含哪些字段（这就是「设置」）**：新建/编辑预设时，勾选要纳入的字段，按组（画质/音频/控制/录制/窗口/副屏）展示。
3. **merge 语义**：`load_preset` 合并到当前 state，不替换。
4. **单一可信路径**：收敛模块级函数 + 类双套为 `PresetManager` 单一 API（保留 `presets_dir()` 作为路径函数）。
5. **向后兼容**：旧版整态 JSON 文件能读、读时剥离连接键，下次保存自动迁移为新 schema。
6. **不改逻辑层行为**：`launcher.py` / `workers` / 各 tab 字段声明不动；只新增「字段白名单」供预设读写过滤。

## 2. 字段白名单（具体，来自现有 `self.register` 审计）

### 2.1 可入预设的参数键 `PRESETTABLE_KEYS`（共 35 个，来自各 Tab 的 `register`）
- **画质（video）7**：`vcodec` `maxSize` `bitrate` `maxFps` `crop` `capOri` `noVideo`
- **音频（audio）5**：`audio` `noAudioPlay` `acodec` `abitrate` `abuffer`
- **控制（control）9**：`control` `otg` `keyboard` `mouse` `gamepad` `showTouches` `turnOff` `stayAwake` `powerOff`
- **录制（record）3**：`record` `recPath` `recFmt`
- **窗口（window）10**：`fullscreen` `ontop` `borderless` `noWindow` `noSaver` `winTitle` `renderFit` `winX` `winY` `winW` `winH`
- **副屏（display）1**：`displayId`

### 2.2 连接/运行时键（**排除**，永不入预设）
`connMode` `device` `ip` `port` `preset_name` `running`
> `expert` 视图分层开关：建议**不包含**（属 UI 开关非 scrcpy 参数）；如后续需要可单独讨论。

白名单集中定义于 `core/presets.py`（或新建 `core/state_schema.py`），提供 `is_presettable(key)` 与 `PRESETTABLE_GROUPS`（供 GUI 分组渲染复选框）。

## 3. 新存储 schema（`core/presets.py`）

```json
{
  "version": 1,
  "name": "游戏低延迟",
  "meta": { "description": "低延迟串流", "created": "2026-07-23T20:00:00", "updated": "2026-07-23T20:00:00" },
  "params": { "vcodec": "h265", "bitrate": "8", "maxFps": "60", "control": true }
}
```

- `PresetManager` 单一 API：`list()` / `load(name) -> dict|None` / `save(name, params, description="")` / `rename(old,new)` / `delete(name)` / `exists(name)`。
- **保存过滤**：`save` 只写 `PRESETTABLE_KEYS` 内的键；连接键被静默丢弃。
- **文件名 sanitize**：`name` 去除 `\ / : * ? " < > |` 与首尾空格；空名拒绝。新建同名预设由 GUI（`PresetManageDialog._on_save`）先 `presets.exists` 检查并弹「覆盖确认」，确认才覆盖；`presets.save` 本身对已有文件直接覆盖（更新语义）。
- **向后兼容**：`load` 检测——有 `params` 键 → 新 schema；否则视为旧整态，剥离排除键后当 `params` 返回（下次保存自动迁移）。
- 路径：`presets_dir()` 沿用（frozen → `~/.scrcpy-gui/presets`；源码 → `presets/`）。删除模块级 `save/load/list_presets` 的重复实现，改为 `PresetManager` 的内部调用或薄壳。

## 4. Controller 改造（`app/controller.py`）

| 方法 | 新行为 |
|------|--------|
| `load_preset(name)` | `params = presets.load(name)["params"]`；`for k,v in params.items(): if is_presettable(k): self.state[k]=v`（**merge**）；`self.state["preset_name"]=name`；`stateChanged` + `commandChanged` 发射。**不碰连接键**。 |
| `save_preset(name, include_keys=None, description="")` | `include = include_keys or PRESETTABLE_KEYS`；`params = {k: self.state[k] for k in include if is_presettable(k) and k in self.state}`；`presets.save(name, params, description)`。 |
| `update_preset(name, include_keys, description)` | 重新以当前 state 的勾选字段保存（即「编辑/设置」入口）。 |
| `rename_preset(old,new)` | 同前；迁移 `state["preset_name"]` 若命中。 |
| `delete_preset(name)` | 删除；若 `state["preset_name"]==name` → 置 `""` 并 `stateChanged`。 |

> 关键修复：`load_preset` 从「整体替换」改为「合并」，彻底解决「选预设冲掉设备/IP」。

## 5. GUI 改造（`ui/preset_panel.py`）

### 5.1 选择（保持下拉 + 管理按钮，对齐设计稿）
- `PresetPanel` 下拉不变；选中 → `presetChosen(name)` → `controller.load_preset`（现 merge，安全）。
- 下拉正确反映当前 `state["preset_name"]`。

### 5.2 管理对话框 `PresetManageDialog` 重做（含「设置」）
- **基本信息区**：名称（编辑时只读）+ 描述 `QLineEdit`。
- **包含字段区（= 设置核心）**：按 `PRESETTABLE_GROUPS` 渲染分组复选框，默认全选；勾选哪些存哪些。新建/编辑均经此配置。
- **操作**：保存 / 另存为（save as）、改名、删除（带活动预设清理）、复制。
- 删除走 `controller.delete_preset`；复制走 `controller.presets.save(新名, 原params)`（不触发 load，避免扰动视图）。
- 关闭后同步下拉 + 当前预设名。

## 6. 分阶段执行计划

| 阶段 | 文件 | 内容 | 验收 |
|------|------|------|------|
| **P1** | `core/presets.py` | 定义 `PRESETTABLE_KEYS` / `PRESETTABLE_GROUPS` / `is_presettable`；新 schema（params+meta）；sanitize；收敛双路径为 `PresetManager`；旧文件迁移读取 | 单测：schema 读写、sanitize、旧文件迁移、过滤连接键 |
| **P2** | `app/controller.py` | `load_preset` 改 merge；`save_preset` 加 `include_keys`+`description`；新增 `update_preset`；`delete_preset` 清活动名 | 单测：merge 不碰连接键、保存只含勾选字段、删活动清 preset_name |
| **P3** | `ui/preset_panel.py` | 管理对话框重做（描述 + 分组字段勾选 = 设置）；保存/另存/改名/删除/复制走 controller；下拉选择保持 | 单测：勾选仅存勾选字段、选择 merge 不重置设备、删活动清下拉 |
| **P4** | `ui/main_window.py` | 确认 `load_preset` merge 后 `stateChanged` 回填正确；删除活动预设后下拉清空无悬空 | 集成冒烟 |
| **P5** | `tests/*` | 更新 `test_presets.py` / `test_preset_panel.py` / `test_controller.py`；保留旧用例语义 | 全量 `pytest` 绿 |
| **P6** | 验证 | 系统 Python3.12 + offscreen 全量回归；`python main.py` 真实拉起目视（下拉选预设不打断连接、管理对话框可勾选字段、删除活动预设下拉清空） | 101+ 通过、目视 OK |

## 7. 测试与验收清单
- [ ] `save` 仅写 `PRESETTABLE_KEYS`；连接键被丢弃
- [ ] 文件名含非法字符被 sanitize；空名拒绝
- [ ] 旧版整态 JSON 能读并迁移
- [ ] `load_preset` 合并后 `device`/`ip`/`connMode` 不变
- [ ] `save_preset(include_keys=[...])` 仅存勾选字段
- [ ] 删除活动预设 → `state["preset_name"]=""` 且下拉回到「（无预设）」
- [ ] 管理对话框「设置」字段勾选生效
- [ ] 全量 `pytest` 通过、无回归

## 8. 风险与回退
- **风险**：旧预设文件（整态）被新代码读取后下次保存变新 schema——属预期迁移，无数据丢失（连接键本就不该存）。
- **回退**：本重构仅改预设链路，若出问题可 `git revert` 相关文件；`launcher/workers/tabs` 不受影响。
- **不打包**：本轮不重打 exe（沿用此前「不打包直接源码运行」决策）；如需打包，注意 `presets` 落 `~/.scrcpy-gui` 已支持。

## 9. 不在本次范围
- 全局设置对话框（默认启动预设/主题/存储位置）——用户本轮选择的是「预设内字段配置」作为「设置」，未选全局设置，故不纳入。
- 设计稿预设栏 UI 改动（保持下拉+管理按钮，符合 redesign.html）。
- 多设备芯片式重设计（独立 deferred 项）。

## 10. 实现备注（2026-07-23 落地）

- **白名单实际为 36 键，非方案文字中的 35**：方案把「窗口」组标注为 10，但其枚举实列 11 个（`fullscreen/ontop/borderless/noWindow/noSaver/winTitle/renderFit/winX/winY/winW/winH`），合计 7+5+9+3+11+1=36。实现严格按枚举列出，已通过 `test_whitelist_integrity`。
- **`wifiOpt` 决策（2026-07-24 二次确认）**：方案 §2.1 的 35/36 键枚举未含 `wifiOpt`，且经评估 **不补入白名单**。原因：`wifiOpt` 是 `launcher.py` 的排他式画质档位（`if s.get("wifiOpt") ... else ...`），与手动 `bitrate`/`maxSize` 互斥生效；若补入白名单，预设同时存 `wifiOpt=on` 与 `bitrate=8M` 会产生「死值」歧义。最终采用更简单且无歧义的方案：**无线优化开启时禁用预设下拉（不可选预设）**，从根上避免冲突。见 §10.2 与 `ui/preset_panel.py:set_preset_selectable` / `ui/main_window.py:_on_state`。
- 收敛双路径：`core/presets.py` 删除模块级 `save/load`（保留 `presets_dir()` 与 `list_presets()` 薄壳），全部 IO 归 `PresetManager` 单一 API；`app/controller.py` 的 `load_preset` 改为 merge，新增 `update_preset`，`rename_preset`/`delete_preset` 同步清理 `preset_name`；`ui/preset_panel.py` 的 `PresetManageDialog` 重做（名称只读+描述+分组字段勾选树=设置），`PresetPanel.set_current` 在空名时回到空白项（修复删除活动预设后下拉悬空）。
- 验证：`pytest` 全量 110 用例通过（offscreen）。

### 10.1 补充（2026-07-24，真机遍历交叉验证）

- **真机 harness 实际跑出 `core/launcher.py` 两处 bug 并修复**：`--audio-bit-rate` 参数名错误、`otg` 模式下 `keyboard/mouse` 互斥收敛。详见 `docs/real-device-test-plan.md` §9。**这两处超出本预设重构范围**（本计划 §0 明确「不触碰 `core/launcher.py`」），作为独立修复处理，不影响预设链路；预设读写逻辑、白名单过滤均未改动。
- **两项「遗留偏差」维持原判，待用户拍板，未被本次遍历改变**：
  1. 白名单实际 **36 键**（方案 §2.1 文字写 35），实现按枚举正确列出，计数为文档笔误，非逻辑问题。
  2. **`wifiOpt` 决策已定案（见 §10.2）**：经真机遍历证实 `wifiOpt` 是 `launcher.py` 真实使用的画质参数（覆盖为 `-b 2M -m 800`），但因其与 `bitrate`/`maxSize` 互斥生效，**最终不补入白名单**，改为「无线优化开启时禁用预设下拉」。本项不再是待拍板项。

### 10.2 最终决策：无线优化激活时禁用预设选择（2026-07-24）

**背景**：`wifiOpt` 是排他式画质档位——开启时 `launcher.py` 直接拼 `-b 2M -m 800`，忽略手动 `bitrate`/`maxSize`（见 `core/launcher.py` 的 `if s.get("wifiOpt") ... else ...`）。若把 `wifiOpt` 补入预设白名单，预设中「同时存 `wifiOpt=on` + `bitrate=8M`」会产生歧义死值。

**采用方案（更简洁、零歧义）**：**无线优化勾选激活时，预设下拉不可选**；关闭后恢复。从根上切断「预设覆盖 vs 无线优化覆盖」的冲突，无需改白名单、无需改 `launcher.py`。

**改动文件**：
- `ui/preset_panel.py`：新增 `set_preset_selectable(enabled)`——`enabled=False` 时禁用下拉并提示「无线优化开启时预设不可用」；仅阻断「选预设加载」，管理对话框（保存/改名/复制/删除）不受影响。
- `ui/main_window.py`：`_on_state` 中随 `wifiOpt` 同步调用 `self.preset_panel.set_preset_selectable(not wifi_opt)`（每次状态回填都生效）。**B5 修复补充**：构造末尾显式调用 `_on_state(self._controller.state)`，使初始 `wifiOpt=True`（合法持久化场景）时预设下拉也在启动即禁用，而非依赖控件默认值巧合。
- `tests/test_preset_panel.py`：新增 `test_set_preset_selectable_toggles_combo` 守住该行为。

**验证**：离线全量 `pytest -m "not real_device"` 172 passed / 0 failed；`test_set_preset_selectable_toggles_combo` 通过。
