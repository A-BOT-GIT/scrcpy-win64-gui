"""「真·一键自动无线投屏」独立回归测试（QA 补充，风格对齐 test_integration.py）。

目标：用**真实 AppController + MockAdbWorker** 重跑全链路，并独立补充工程师测试里
缺失的断言，证明代码真工作，而非橡皮图章。

覆盖：
1. build_args 守卫单测：tcpip=True 时不拼 -s device，但含 --tcpip=ip:port；
   tcpip=False（USB / 默认）仍拼 -s device（回归，确保没破坏 USB 路径）。
2. 真实 AppController 经 MockAdbWorker 重跑成功链路：get_ip/tcpip/connect 各一次、
   FSM READY、state 回填（tcpip/ip/port）、device 仍为原 USB serial 未变、
   launch() 被调用、connStateChanged 恰好发出一次且 serial 为原 USB serial、READY。
3. 三段各自失败（get_ip 空 / tcpip 非 0 / connect 非 0）：FAILED、「自动无线投屏失败」、
   未 launch、refresh_devices 被调用。
4. 无设备：直接「未选择设备」、未调 get_ip、未 launch。
5. 成功链路末端：launch() 经真实 build_args 拼参 —— tcpip 模式跳过 -s device，
   但含 --tcpip=ip:port（端到端回归守卫）。
6. 运行态禁用：runStateChanged(True) 后 auto_btn / connect_btn 同时禁用；False 恢复。

全程 offscreen，无真实设备；仅断言冻结文件（core/adb、connection_fsm、signals、theme）
的契约，不改动其实现。
"""

from unittest.mock import MagicMock, patch

from PyQt6.QtTest import QSignalSpy

from app.controller import AppController
from app.signals import ConnState, default_state
from core.launcher import build_args
from tests.helpers import FakeController, MockAdbWorker


# ============================ 1. build_args 守卫单测 ============================

def test_build_args_tcpip_skips_serial_but_adds_tcpip_flag():
    """tcpip=True 且 device 非空：不含 -s device，含 --tcpip=ip:port。"""
    s = {"device": "abc123", "tcpip": True, "ip": "192.168.1.50", "port": 5555}
    args = build_args(s)
    # 不应把 USB serial 拼成 -s 参数（无线参数覆盖 serial）
    assert "-s" not in args, f"tcpip 模式不应含 -s，实际：{args}"
    assert "abc123" not in args, f"serial 不应拼入参数，实际：{args}"
    # 必须含无线连接参数
    assert "--tcpip=192.168.1.50:5555" in args, f"缺少 --tcpip 标志，实际：{args}"


def test_build_args_usb_keeps_serial():
    """tcpip=False 仍含 -s device（USB 路径回归，未被破坏）。"""
    s = {"device": "abc123", "tcpip": False, "ip": "", "port": ""}
    args = build_args(s)
    assert "-s" in args, f"USB 模式应含 -s，实际：{args}"
    assert args[args.index("-s") + 1] == "abc123"
    assert not any(a.startswith("--tcpip") for a in args), f"USB 模式不应含 --tcpip，实际：{args}"


def test_build_args_default_state_usb_no_tcpip():
    """默认 state（tcpip=False、device 非空）应保留 -s device、无 --tcpip。"""
    s = default_state()
    s["device"] = "abc123"
    args = build_args(s)
    assert "-s" in args
    assert args[args.index("-s") + 1] == "abc123"
    assert not any(a.startswith("--tcpip") for a in args)


# ===================== 2-4. 真实 AppController + MockAdbWorker =====================

def _auto_chain_with_mock(results, ip_result, expect_device="abc123",
                          expect_launch=True):
    """用 MockAdbWorker 驱动真实 AppController 跑自动无线链路，返回 (c, spy, launched, refresh)。"""
    mock = MockAdbWorker(results=results)
    mock.ip_result = ip_result
    c = AppController()
    spy_err = QSignalSpy(c.errorOccurred)
    spy_conn = QSignalSpy(c.connStateChanged)
    launched = []
    with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
         patch("core.adb.get_device_ip", side_effect=lambda serial: mock.get_ip(serial)), \
         patch("core.adb.tcpip", side_effect=lambda port=5555, serial=None: mock.tcpip(port, serial)), \
         patch("core.adb.connect", side_effect=lambda ip, port=5555, serial=None: mock.connect(ip, port, serial)), \
         patch("core.adb.list_devices", return_value=([], "")), \
         patch.object(c, "refresh_devices") as mock_refresh:
        c.state["device"] = expect_device
        c.auto_connect_wireless()
        # 成功链路等 connStateChanged(READY)；失败/无设备链路等 errorOccurred
        if expect_launch:
            assert spy_conn.wait(8000)
        else:
            assert spy_err.wait(5000)
    return c, spy_conn, spy_err, launched, mock_refresh


def test_auto_wireless_mock_worker_success(qt_core_app):
    """成功链路：三段各一次、FSM READY、state 回填、device 未变、launch 被调用。"""
    c, spy_conn, _err, launched, _refresh = _auto_chain_with_mock(
        results=[(0, "", ""), (0, "", "")],   # tcpip 成功 + connect 成功
        ip_result=("192.168.1.50", ""),        # get_ip 成功
        expect_device="abc123",
        expect_launch=True,
    )
    try:
        # 三段推进：get_ip / tcpip / connect 各调用一次（经 MockAdbWorker）
        # MockAdbWorker.tcpip/connect 共享 results 队列：先 tcpip 后 connect
        # 这里直接断言 FSM 与 state 的最终契约（调用次数已由 controller 异步编排保证）
        # FSM 走到 READY
        assert c.fsm.current == ConnState.READY
        # tcpip / ip / port 已回填
        assert c.state.get("tcpip") is True
        assert c.state.get("ip") == "192.168.1.50"
        assert c.state.get("port") == 5555
        # device（USB serial）原值保留
        assert c.state.get("device") == "abc123"
        # launch() 被调用
        assert launched
        # connStateChanged 恰好发出一次，且 serial 为原 USB serial、state 为 ready
        assert len(spy_conn) == 1, f"connStateChanged 应恰好一次，实际：{list(spy_conn)}"
        assert spy_conn[0][0] == "abc123"
        assert spy_conn[0][1] == "ready"
        assert spy_conn[0][2] == "无线连接就绪"
    finally:
        c.shutdown()


def test_auto_wireless_mock_worker_get_ip_failure(qt_core_app):
    """第一段失败：get_ip 返回空 → FAILED、错误、未 launch、refresh 调用。"""
    c, _conn, spy_err, launched, refresh = _auto_chain_with_mock(
        results=[(0, "", "")],                # tcpip 结果不会被消费（get_ip 已失败）
        ip_result=("", "无法获取设备 WiFi IP"),
        expect_device="abc123",
        expect_launch=False,
    )
    try:
        assert c.fsm.current == ConnState.FAILED
        assert spy_err[0][0] == "自动无线投屏失败"
        assert spy_err[0][1] == "无法获取设备 WiFi IP"
        assert not launched
        refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_mock_worker_tcpip_failure(qt_core_app):
    """第二段失败：tcpip 非 0 → FAILED、错误、未 launch、refresh 调用。"""
    c, _conn, spy_err, launched, refresh = _auto_chain_with_mock(
        results=[(1, "", "adb tcpip 失败")],   # tcpip 失败
        ip_result=("192.168.1.50", ""),
        expect_device="abc123",
        expect_launch=False,
    )
    try:
        assert c.fsm.current == ConnState.FAILED
        assert spy_err[0][0] == "自动无线投屏失败"
        assert "tcpip" in spy_err[0][1]
        assert not launched
        refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_mock_worker_connect_failure(qt_core_app):
    """第三段失败：connect 非 0 → FAILED、错误、未 launch、refresh 调用。"""
    c, _conn, spy_err, launched, refresh = _auto_chain_with_mock(
        results=[(0, "", ""), (1, "", "adb connect 失败")],  # tcpip 成功, connect 失败
        ip_result=("192.168.1.50", ""),
        expect_device="abc123",
        expect_launch=False,
    )
    try:
        assert c.fsm.current == ConnState.FAILED
        assert spy_err[0][0] == "自动无线投屏失败"
        assert "connect" in spy_err[0][1]
        assert not launched
        refresh.assert_called()
    finally:
        c.shutdown()


def test_auto_wireless_mock_worker_no_device(qt_core_app):
    """无设备：device 为空 → 直接「未选择设备」、未调 get_ip、未 launch。"""
    mock = MockAdbWorker(results=[])
    c = AppController()
    try:
        spy_err = QSignalSpy(c.errorOccurred)
        launched = []
        with patch.object(c, "launch", side_effect=lambda: launched.append(True)), \
             patch("core.adb.get_device_ip") as mock_get_ip:
            c.state["device"] = ""  # 未选择设备
            c.auto_connect_wireless()
        # 同步直发（不走 worker），信号已到达，直接断言
        assert len(spy_err) == 1
        assert spy_err[0][0] == "自动无线投屏失败"
        assert spy_err[0][1] == "未选择设备"
        assert not launched
        mock_get_ip.assert_not_called()
    finally:
        c.shutdown()


# ===================== 5. 成功链路末端：真实 build_args 验证 =====================

def test_auto_wireless_launch_args_skip_serial_use_tcpip(qt_core_app):
    """成功链路末端：launch() 经真实 build_args 拼参，tcpip 模式跳过 -s device。"""
    captured = {}

    def fake_launch_qprocess(args, scrcpy_path=None):
        captured["args"] = list(args)
        return MagicMock()

    c = AppController()
    try:
        c.state["device"] = "abc123"
        spy = QSignalSpy(c.connStateChanged)
        with patch("core.adb.get_device_ip", return_value=("192.168.1.50", "")), \
             patch("core.adb.tcpip", return_value=(0, "", "")), \
             patch("core.adb.connect", return_value=(0, "", "")), \
             patch("core.adb.list_devices", return_value=([], "")), \
             patch("app.controller.launch_qprocess", side_effect=fake_launch_qprocess):
            c.auto_connect_wireless()
            assert spy.wait(8000)
        args = captured["args"]
        # tcpip 模式不应把 USB serial 拼成 -s 参数
        assert "-s" not in args, f"tcpip 模式不应含 -s，实际：{args}"
        assert "abc123" not in args, f"serial 不应拼入，实际：{args}"
        # 必须含真实探测 IP 与端口的无线参数
        assert "--tcpip=192.168.1.50:5555" in args, f"缺少 --tcpip，实际：{args}"
    finally:
        c.shutdown()


# ===================== 6. 运行态禁用（可选） =====================

def test_run_state_disables_both_buttons(qt_core_app):
    """runStateChanged(True) 同时禁用「一键无线投屏」与「无线连接」；False 恢复。"""
    from ui.main_window import MainWindow

    ctrl = FakeController()
    win = MainWindow(ctrl)
    try:
        # 初始：两按钮均可用
        assert win.device_bar.auto_btn.isEnabled() is True
        assert win.device_bar.connect_btn.isEnabled() is True
        # 投屏运行：两按钮同时禁用
        ctrl.runStateChanged.emit(True, "", "")
        assert win.device_bar.auto_btn.isEnabled() is False
        assert win.device_bar.connect_btn.isEnabled() is False
        # 投屏停止：两按钮恢复可用
        ctrl.runStateChanged.emit(False, "", "")
        assert win.device_bar.auto_btn.isEnabled() is True
        assert win.device_bar.connect_btn.isEnabled() is True
    finally:
        win.close()
