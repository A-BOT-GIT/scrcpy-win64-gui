"""T7 全链路集成测试：FakeController + MockAdbWorker 覆盖 6 场景。

场景：
1. 启动 scrcpy → 停止
2. 无线连接状态机（idle→tcpip→connecting→ready / failed）
3. 预设加载回填（命令预览 + Tab 状态回填）
4. 设备刷新（同步注入设备列表，GUI 回填下拉）
5. 错误横幅（顶部红条 ≥3s 锁定 + 查看日志；到期解锁可关闭）

全程 offscreen，无真实设备；信号经 DirectConnection 同步驱动 MainWindow 反应。
"""

from PyQt6.QtTest import QTest

from app.signals import ConnState
from tests.helpers import FakeController
from ui.main_window import MainWindow


def _make_window(results=None) -> MainWindow:
    ctrl = FakeController(results)
    win = MainWindow(ctrl)
    win.show()
    return win


# ---------------- 1. 启动 / 停止 ----------------
def test_launch_updates_run_status(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.launch()
        assert ctrl.launched is True
        assert "运行中" in win.status_label.text()
        assert win.run_dot.styleSheet().find("#34d399") >= 0  # 翠绿强调色
    finally:
        win.close()


def test_stop_resets_run_status(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.launch()
        ctrl.stop()
        assert ctrl.stopped is True
        assert win.status_label.text() == "已停止"
    finally:
        win.close()


# ---------------- 2. 无线连接状态机（5 态） ----------------
def test_wireless_fsm_reaches_ready(qt_core_app):
    win = _make_window(results=[(0, "", ""), (0, "", "")])  # tcpip 成功 + connect 成功
    try:
        ctrl = win._controller
        ctrl.set_value("ip", "192.168.1.20")
        ctrl.connect_wireless()
        # 状态机迁移到 READY
        assert ctrl.fsm.current == ConnState.READY
        # 设备栏显示已就绪
        assert win.device_bar.conn_label.text() == "已就绪"
    finally:
        win.close()


def test_wireless_fsm_emits_sequence(qt_core_app):
    from PyQt6.QtTest import QSignalSpy

    win = _make_window(results=[(0, "", ""), (0, "", "")])
    try:
        ctrl = win._controller
        ctrl.set_value("ip", "192.168.1.20")
        spy = QSignalSpy(ctrl.connStateChanged)
        ctrl.connect_wireless()
        states = [s[1] for s in spy]
        assert states == ["tcpip", "connecting", "ready"]
    finally:
        win.close()


def test_wireless_fsm_tcpip_failure(qt_core_app):
    win = _make_window(results=[(1, "", "adb tcpip 失败")])  # tcpip 失败
    try:
        ctrl = win._controller
        ctrl.set_value("ip", "192.168.1.20")
        ctrl.connect_wireless()
        assert ctrl.fsm.current == ConnState.FAILED
        # 错误横条弹出
        assert win.status_banner.isVisible()
        assert win.status_banner._title.text() == "无线连接失败"
    finally:
        win.close()


def test_wireless_fsm_connect_failure(qt_core_app):
    win = _make_window(results=[(0, "", ""), (1, "", "adb connect 失败")])  # tcpip 成功, connect 失败
    try:
        ctrl = win._controller
        ctrl.set_value("ip", "192.168.1.20")
        ctrl.connect_wireless()
        assert ctrl.fsm.current == ConnState.FAILED
        assert win.status_banner.isVisible()
    finally:
        win.close()


def test_back_to_usb_resets_fsm(qt_core_app):
    win = _make_window(results=[(0, "", ""), (0, "", "")])
    try:
        ctrl = win._controller
        ctrl.set_value("ip", "192.168.1.20")
        ctrl.connect_wireless()
        assert ctrl.fsm.current == ConnState.READY
        ctrl.back_to_usb()
        assert ctrl.fsm.current == ConnState.IDLE
        assert win.device_bar.conn_label.text() == "空闲"
    finally:
        win.close()


# ---------------- 3. 预设加载回填 ----------------
def test_preset_load_backfills_command_and_tabs(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.set_value("bitrate", "8M")
        ctrl.load_preset("demo")
        # 命令预览回填（含 scrcpy 与 bitrate）
        preview = win.command_panel.view.toPlainText()
        assert "scrcpy" in preview
        assert "8M" in preview
        # 状态回填到各 Tab（无异常，且 preset_name 进入 state）
        assert ctrl.state.get("preset_name") == "demo"
    finally:
        win.close()


# ---------------- 4. 设备刷新（异步注入） ----------------
def test_device_refresh_populates_combo(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.refresh_devices()
        combo = win.device_bar.device_combo
        # 前置「未选择」+ 注入的虚拟设备
        assert combo.findData("abc123") >= 0
        assert combo.count() >= 2
    finally:
        win.close()


# ---------------- 5. 错误横幅（≥3s 锁定 + 查看日志） ----------------
def test_error_banner_shows_and_locks(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.errorOccurred.emit("启动失败", "scrcpy 退出码非 0")
        # 顶部红条可见
        assert win.status_banner.isVisible()
        assert win.status_banner._title.text() == "启动失败"
        assert win.status_banner._detail.text() == "scrcpy 退出码非 0"
        # 保活期内锁定：手动关闭无效
        assert win.status_banner._unlocked is False
        win.status_banner._on_close_clicked()
        assert win.status_banner.isVisible()  # 仍可见（锁定）
        # 日志面板记录了该错误
        assert "启动失败" in win.log_panel.log_view.toPlainText()
    finally:
        win.close()


def test_error_banner_unlocks_after_3s(qt_core_app):
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.errorOccurred.emit("启动失败", "scrcpy 退出码非 0")
        assert win.status_banner._unlocked is False
        QTest.qWait(3100)
        # 保活到期：解锁，手动关闭可隐藏
        assert win.status_banner._unlocked is True
        win.status_banner._on_close_clicked()
        assert win.status_banner.isVisible() is False
    finally:
        win.close()


# ---------------- 6. 一键无线投屏（自动链路） ----------------
# 成功链路用 FakeController（GUI 集成，同步）；异步三段推进 / 失败 / 无设备用真实
# AppController + patched core.adb，对齐 test_controller 的异步编排风格。

def test_auto_wireless_gui_success(qt_core_app):
    """GUI 一键：点按 → 成功链路 → launch 被调用、state 回填、device bar 就绪。"""
    win = _make_window()
    try:
        ctrl = win._controller
        ctrl.set_value("device", "abc123")
        ctrl.auto_connect_wireless()
        # 同步成功链路：launch 被调用
        assert ctrl.launched is True
        # tcpip / ip / port 已回填
        assert ctrl.state.get("tcpip") is True
        assert ctrl.state.get("ip") == "192.168.1.50"
        assert ctrl.state.get("port") == 5555
        # connStateChanged(READY) → device bar 显示「已就绪」
        assert win.device_bar.conn_label.text() == "已就绪"
    finally:
        win.close()


def test_auto_wireless_async_success(qt_core_app):
    """真实 AppController 异步链路：三段推进 → FSM READY、回填、launch。"""
    from unittest.mock import patch
    from PyQt6.QtTest import QSignalSpy

    from app.controller import AppController
    from app.signals import ConnState

    c = AppController()
    try:
        c.state["device"] = "abc123"
        spy = QSignalSpy(c.connStateChanged)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip", return_value=("192.168.1.50", "")) as m_ip, \
             patch("core.adb.tcpip", return_value=(0, "", "")) as m_tcpip, \
             patch("core.adb.connect", return_value=(0, "", "")) as m_connect, \
             patch("core.adb.list_devices", return_value=([], "")):
            c.auto_connect_wireless()
            assert spy.wait(8000)
        # 三段推进：get_ip / tcpip / connect 依次各调用一次
        assert m_ip.call_count == 1
        assert m_tcpip.call_count == 1
        assert m_connect.call_count == 1
        # FSM 走到 READY
        assert c.fsm.current == ConnState.READY
        # tcpip / ip / port 已回填（不回填空 connMode / device）
        assert c.state.get("tcpip") is True
        assert c.state.get("ip") == "192.168.1.50"
        assert c.state.get("port") == 5555
        assert c.state.get("device") == "abc123"
        # launch() 被调用
        assert launched
        # connStateChanged 发 READY
        assert any(s[1] == "ready" for s in spy)
    finally:
        c.shutdown()


def test_auto_wireless_get_ip_failure(qt_core_app):
    """第一段失败：get_ip 返回空 → to_failed、错误、未 launch、refresh 被调用。"""
    from unittest.mock import patch
    from PyQt6.QtTest import QSignalSpy

    from app.controller import AppController
    from app.signals import ConnState

    c = AppController()
    try:
        c.state["device"] = "abc123"
        spy = QSignalSpy(c.errorOccurred)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip", return_value=("", "无法获取设备 WiFi IP")), \
             patch.object(c, "refresh_devices") as mock_refresh:
            c.auto_connect_wireless()
            assert spy.wait(5000)
        assert c.fsm.current == ConnState.FAILED
        assert spy[0][0] == "自动无线投屏失败"
        assert spy[0][1] == "无法获取设备 WiFi IP"
        assert not launched  # 未 launch
        mock_refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_tcpip_failure(qt_core_app):
    """第二段失败：tcpip 非 0 → to_failed、错误、未 launch、refresh 被调用。"""
    from unittest.mock import patch
    from PyQt6.QtTest import QSignalSpy

    from app.controller import AppController
    from app.signals import ConnState

    c = AppController()
    try:
        c.state["device"] = "abc123"
        spy = QSignalSpy(c.errorOccurred)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip", return_value=("192.168.1.50", "")), \
             patch("core.adb.tcpip", return_value=(1, "", "adb tcpip 失败")), \
             patch("core.adb.connect", return_value=(0, "", "")), \
             patch.object(c, "refresh_devices") as mock_refresh:
            c.auto_connect_wireless()
            assert spy.wait(5000)
        assert c.fsm.current == ConnState.FAILED
        assert spy[0][0] == "自动无线投屏失败"
        assert "tcpip" in spy[0][1]
        assert not launched  # 未 launch
        mock_refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_connect_failure(qt_core_app):
    """第三段失败：connect 非 0 → to_failed、错误、未 launch、refresh 被调用。"""
    from unittest.mock import patch
    from PyQt6.QtTest import QSignalSpy

    from app.controller import AppController
    from app.signals import ConnState

    c = AppController()
    try:
        c.state["device"] = "abc123"
        spy = QSignalSpy(c.errorOccurred)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip", return_value=("192.168.1.50", "")), \
             patch("core.adb.tcpip", return_value=(0, "", "")), \
             patch("core.adb.connect", return_value=(1, "", "adb connect 失败")), \
             patch.object(c, "refresh_devices") as mock_refresh:
            c.auto_connect_wireless()
            assert spy.wait(5000)
        assert c.fsm.current == ConnState.FAILED
        assert spy[0][0] == "自动无线投屏失败"
        assert "connect" in spy[0][1]
        assert not launched  # 未 launch
        mock_refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_no_device(qt_core_app):
    """无设备：device 为空 → 直接「未选择设备」错误、未 launch、未探测 IP。"""
    from unittest.mock import patch
    from PyQt6.QtTest import QSignalSpy

    from app.controller import AppController

    c = AppController()
    try:
        c.state["device"] = ""  # 未选择设备
        spy = QSignalSpy(c.errorOccurred)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip") as mock_get_ip:
            c.auto_connect_wireless()
        # 同步直发（不走 worker），直接断言已捕获错误，无需 spy.wait（wait 仅对
        # 等待期间到达的信号有效，此处信号发出早于 wait 起点）
        assert len(spy) == 1
        assert spy[0][0] == "自动无线投屏失败"
        assert spy[0][1] == "未选择设备"
        assert not launched  # 未 launch
        mock_get_ip.assert_not_called()  # 未走到 get_device_ip
    finally:
        c.shutdown()
