"""T7 集成测试用 FakeController + MockAdbWorker（无真实设备）。

仅供 tests/ 使用，不属于应用运行时。

``FakeController`` 实现 ``AppController`` 的公开契约（继承 ``ControllerSignals``，
信号签名完全一致），内部用真实 ``ConnectionStateMachine`` 驱动 5 态，并经由可注入
结果的 ``MockAdbWorker`` 模拟 adb 成功/失败序列，使全链路（启动/停止/无线状态机/
设备刷新/预设回填/错误横条）可确定性验证，无需真实设备或子线程。
"""

from app.connection_fsm import ConnectionStateMachine
from app.signals import ConnState, ControllerSignals, default_state


class _FakePresets:
    """极简预设管理器替身：仅满足 PresetPanel 构造时的 ``.list()`` 调用。"""

    def list(self) -> list:
        return []


class MockAdbWorker:
    """可注入结果的 mock adb worker：方法返回 (code, out, err)。

    构造时传入 ``results`` 列表，依次作为 tcpip / connect / usb 的返回值；
    列表用尽后默认返回成功 ``(0, "", "")``。``list_devices`` 固定返回一台虚拟设备。
    """

    def __init__(self, results: list | None = None) -> None:
        self.results = list(results or [])
        self._i = 0
        # get_ip 预设返回值（模拟 core.adb.get_device_ip 的 (ip, err) 二元组契约）
        self.ip_result: tuple = ("192.168.1.50", "")

    def _next(self) -> tuple:
        if self._i < len(self.results):
            r = self.results[self._i]
            self._i += 1
            return r
        return (0, "", "")

    def list_devices(self) -> tuple:
        return ([("abc123", "device", "Pixel 6")], "")

    def get_ip(self, serial: str | None = None) -> tuple:
        """返回 (ip, err)，模拟 core.adb.get_device_ip 契约。"""
        return self.ip_result

    def tcpip(self, port: int = 5555, serial: str | None = None) -> tuple:
        code, out, err = self._next()
        return code, out, err

    def connect(self, ip: str, port: int = 5555, serial: str | None = None) -> tuple:
        code, out, err = self._next()
        return code, out, err

    def usb(self, serial: str | None = None) -> tuple:
        code, out, err = self._next()
        return code, out, err


class FakeController(ControllerSignals):
    """AppController 的轻量替身：驱动 FSM + 信号 + 注入 mock 结果。"""

    def __init__(self, results: list | None = None) -> None:
        super().__init__()
        self.state: dict = default_state()
        self.fsm = ConnectionStateMachine(self)
        self.worker = MockAdbWorker(results or [])
        self.presets = _FakePresets()
        self.launched = False
        self.stopped = False

    # ---- 工具 ----
    def _preview(self) -> str:
        parts = []
        for k, val in self.state.items():
            if val in ("", None, False):
                continue
            parts.append(f"--{k}={val}")
        return "scrcpy " + " ".join(parts)

    # ---- 公开槽（与 AppController 同签名） ----
    def set_value(self, key: str, value) -> None:
        self.state[key] = value
        self.commandChanged.emit(self._preview())

    def refresh_devices(self) -> None:
        devices, err = self.worker.list_devices()
        self.devicesChanged.emit(devices, err)

    def connect_wireless(self) -> None:
        if self.fsm.current not in (ConnState.IDLE, ConnState.FAILED):
            return
        ip = self.state.get("ip", "")
        if not ip:
            self.errorOccurred.emit("无线连接失败", "未填写 IP 地址")
            return
        self.fsm.to_tcpip("正在开启 TCP/IP 监听")
        self.connStateChanged.emit(
            self.state.get("device", ""), ConnState.TCPIP.value, "正在开启 TCP/IP 监听"
        )
        code, _out, err = self.worker.tcpip()
        if code != 0:
            self.fsm.to_failed(err or "adb tcpip 失败")
            self.errorOccurred.emit("无线连接失败", err or "adb tcpip 失败")
            return
        self.fsm.to_connecting("正在 adb connect")
        self.connStateChanged.emit(
            self.state.get("device", ""), ConnState.CONNECTING.value, "正在 adb connect"
        )
        code2, _out2, err2 = self.worker.connect(ip)
        if code2 != 0:
            self.fsm.to_failed(err2 or "adb connect 失败")
            self.errorOccurred.emit("无线连接失败", err2 or "adb connect 失败")
            return
        self.fsm.to_ready("无线连接就绪")
        self.connStateChanged.emit(
            self.state.get("device", ""), ConnState.READY.value, "无线连接就绪"
        )

    def back_to_usb(self) -> None:
        self.fsm.reset()
        self.connStateChanged.emit(
            self.state.get("device", ""), ConnState.IDLE.value, "已切回 USB"
        )

    def auto_connect_wireless(self) -> None:
        """同步版真·一键自动无线投屏（成功链路模拟，供 GUI 集成测试）。"""
        if self.fsm.current not in (ConnState.IDLE, ConnState.FAILED):
            return
        serial = self.state.get("device", "")
        if not serial:
            self.errorOccurred.emit("自动无线投屏失败", "未选择设备")
            return
        # 设好 state：tcpip/ip/port
        self.state["tcpip"] = True
        self.state["ip"] = "192.168.1.50"
        self.state["port"] = 5555
        # 状态机到 READY，并广播 connStateChanged / runStateChanged
        self.fsm.to_ready("无线连接就绪")
        self.connStateChanged.emit(
            self.state.get("device", ""), ConnState.READY.value, "无线连接就绪"
        )
        self.runStateChanged.emit(True, "", "")
        # 直接拉起投屏
        self.launch()

    def launch(self):
        self.launched = True
        self.runStateChanged.emit(True, "", "")
        self.logLine.emit("scrcpy 已启动")
        return None

    def stop(self) -> None:
        self.stopped = True
        self.runStateChanged.emit(False, "", "")

    def load_preset(self, name: str) -> None:
        self.state["preset_name"] = name
        self.stateChanged.emit(dict(self.state))
        self.commandChanged.emit(self._preview())

    def save_preset(self, name: str) -> None:
        pass

    def rename_preset(self, old: str, new: str) -> None:
        pass

    def delete_preset(self, name: str) -> None:
        pass

    def shutdown(self) -> None:
        pass
