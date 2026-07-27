# 增量设计：真·一键自动无线投屏

> 范围：scrcpy-gui（PyQt6 封装 scrcpy v4.0）。基于 T4 重写后的 MVP 架构做增量。
> 决策来源：用户锁定「真·一键（探测 IP → tcpip → connect → 直接 launch）」；多设备芯片式重设计本次不做（保留 combo，目标取下拉选中 serial）。

## 拍板结论（主理人定）
- **#1 launch 目标参数冲突** → 主推荐：`build_args` 在 `tcpip` 为真时跳过 `-s device` 分支（1 行守卫），保留 `device` 原值（USB serial）。
- **#2 connMode** → 成功后不回填 `"wifi"`。
- **#3 运行态按钮** → 投屏运行时同时禁用「无线连接」与「一键无线投屏」按钮。
- **#4 device** → 保留 USB serial，不改（随 #1）。
- **#5 无设备拦截** → `device` 为空直接报「未选择设备」并 return。

## 文件清单
| 文件 | 动作 |
|---|---|
| `workers/adb_worker.py` | 改：新增 `run_get_ip` |
| `app/controller.py` | 改：新增 `auto_connect_wireless()` + `_on_worker_done` 扩展 `auto_*` 三段 |
| `ui/device_bar.py` | 改：新增「一键无线投屏」按钮 + `autoWirelessClicked` 信号 + `set_auto_enabled()` + busy 禁用 |
| `ui/main_window.py` | 改：接线 `autoWirelessClicked → c.auto_connect_wireless`；`_on_run_state` 接管一键按钮禁用 |
| `core/launcher.py` | 改（T05）：`build_args` tcpip 为真时跳过 `-s device` |
| `tests/helpers.py` | 改：`MockAdbWorker.get_ip` + `FakeController.auto_connect_wireless` |
| `tests/test_integration.py` | 改/增：自动一键链路用例（成功 / 三段各自失败） |
| `core/adb.py` | 不改（`get_device_ip` 保持 `(ip,err)` 二元组） |
| `app/connection_fsm.py` | 不改（5 态复用） |
| `app/signals.py` | 不改（8 信号 + 枚举 + 键复用，不新增） |
| `ui/theme.py` | 不改（配色 token 复用） |

## 关键设计
1. **`run_get_ip` 三元归一化**：`ip,err = adb.get_device_ip(serial)`；`code = 0 if ip else 1`；`self.finished.emit((code, ip, err))`（`out` 槽承载 IP）；异常走 `error.emit`。
2. **`_pending_op` 取值表**：现有 `list / wifi_tcpip / wifi_connect / usb`；新增 `auto_get_ip / auto_tcpip / auto_connect`。
3. **FSM 推进**：`to_tcpip("正在探测设备 WiFi IP")` → `to_tcpip("正在开启 TCP/IP 监听")` → `to_connecting("正在 adb connect")` → `to_ready("无线连接就绪")`；任一段 `code!=0` → `to_failed` 并终止。
4. **成功回填**：`set_value("tcpip", True)` / `set_value("ip", ip)` / `set_value("port", port)`；不动 `connMode`、不动 `device`。
5. **失败统一**：`fsm.to_failed(err)` + `errorOccurred.emit("自动无线投屏失败", err)` + `refresh_devices()`，不 launch。
6. **多设备**：每段 `invokeMethod` 前 `worker.serial = state["device"]`。
7. **busy/运行态禁用**：`set_conn_state` 的 `tcpip`/`connecting` 禁用两个按钮；`runStateChanged` 接管（running=True 禁用一键按钮，False 重新启用）。
8. **红线**：`ui/*` 绝不调用 `core.adb`/subprocess；`DeviceBar` 新按钮只发 `autoWirelessClicked` 信号。

## 调用时序（三段异步 + launch + 失败回滚）
主线程 AppController ↔ 子线程 AdbWorker ↔ ConnectionStateMachine：
1. 用户点「一键无线投屏」→ `autoWirelessClicked` → `auto_connect_wireless()`
2. 前置校验：`device` 非空 & `fsm.current ∈ {IDLE, FAILED}`；否则 return
3. `worker.serial = state["device"]`；`_pending_op="auto_get_ip"`；`fsm.to_tcpip("正在探测设备 WiFi IP")`；`invokeMethod(run_get_ip)`
4. 回调 `auto_get_ip`：`code!=0` → 失败回滚；否则存 `_wifi_ip/_wifi_port`，`_pending_op="auto_tcpip"`，`fsm.to_tcpip(...)`，`invokeMethod(run_tcpip, port)`
5. 回调 `auto_tcpip`：`code!=0` → 失败回滚；否则 `_pending_op="auto_connect"`，`fsm.to_connecting(...)`，`invokeMethod(run_connect, ip, port)`
6. 回调 `auto_connect`：`code!=0` → 失败回滚；否则 `fsm.to_ready(...)` + `connStateChanged(READY)` + 回填 `tcpip/ip/port` + `refresh_devices()` + **`launch()`**
7. 任一段失败：`fsm.to_failed(err)` + `errorOccurred.emit` + `refresh_devices()`，不 launch

## 任务列表（有序）
- **T01** P0：Worker 探测归一化 + 测试替身（adb_worker.py / helpers.py / test_adb.py）
- **T02** P0：控制器三段异步编排（controller.py）
- **T03** P0：视图一键按钮 + 接线 + 运行态禁用（device_bar.py / main_window.py）
- **T04** P0：自动一键链路集成测试（helpers.py / test_integration.py）
- **T05** P1：启动参数守卫（launcher.py 1 行，tcpip 时跳过 `-s device`）
