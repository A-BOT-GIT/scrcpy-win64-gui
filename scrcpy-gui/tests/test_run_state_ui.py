"""运行态/初始态 UI 同步的离线回归测试（无真实设备）。

锁定三类缺陷：
- B3 同类：运行/停止态遗漏切换某控件 enabled（集中映射 _apply_run_ui）。
- 风险 A：运行中因加载预设等状态回填，重新点亮「无线连接」按钮（device_bar 统一仲裁）。
- 风险 B：初始 wifiOpt=True 时预设下拉未禁用（构造末尾主动同步初始态）。

全程 offscreen，FakeController 同步驱动。
"""

from tests.helpers import FakeController
from ui.device_bar import DeviceBar
from ui.main_window import MainWindow


def _make_window(state=None):
    """构造 MainWindow；state 在构造前合并进 controller.state，使初始同步可读到。"""
    ctrl = FakeController()
    if state:
        ctrl.state.update(state)
    win = MainWindow(ctrl)
    win.show()
    return win, ctrl


# ---------------- 初始 idle 态 ----------------
def test_initial_ui_matches_idle_state(qt_core_app):
    win, ctrl = _make_window()
    try:
        assert win.stop_btn.isEnabled() is False
        assert win.launch_btn.isEnabled() is True
        # 默认 wifiOpt=False → 预设下拉可点
        assert win.preset_panel._combo.isEnabled() is True
    finally:
        win.close()


# ---------------- 风险 B：初始 wifiOpt=True 应禁用预设 ----------------
def test_wifi_opt_initial_true_disables_preset(qt_core_app):
    win, ctrl = _make_window({"wifiOpt": True})
    try:
        assert win.preset_panel._combo.isEnabled() is False
        # 运行态控件仍符合 idle 约定
        assert win.stop_btn.isEnabled() is False
        assert win.launch_btn.isEnabled() is True
    finally:
        win.close()


# ---------------- 运行态切换 stop/launch 按钮（B3 同类） ----------------
def test_run_state_toggles_stop_launch_buttons(qt_core_app):
    win, ctrl = _make_window()
    try:
        win._on_run_state(True, None, None)
        assert win.stop_btn.isEnabled() is True
        assert win.launch_btn.isEnabled() is False
        win._on_run_state(False, None, None)
        assert win.stop_btn.isEnabled() is False
        assert win.launch_btn.isEnabled() is True
    finally:
        win.close()


def test_run_state_idempotent(qt_core_app):
    """连续收到相同运行态，UI 稳定不抖动（无残留 enabled 翻转）。"""
    win, ctrl = _make_window()
    try:
        win._on_run_state(False, None, None)
        win._on_run_state(False, None, None)
        assert win.stop_btn.isEnabled() is False
        assert win.launch_btn.isEnabled() is True
        win._on_run_state(True, None, None)
        win._on_run_state(True, None, None)
        assert win.stop_btn.isEnabled() is True
        assert win.launch_btn.isEnabled() is False
    finally:
        win.close()


# ---------------- 风险 A：运行中加载预设不应点亮「无线连接」 ----------------
def test_loading_preset_while_running_keeps_connect_disabled(qt_core_app):
    win, ctrl = _make_window({"connMode": "wifi", "ip": "192.168.1.20"})
    try:
        win._on_run_state(True, None, None)
        assert win.device_bar.connect_btn.isEnabled() is False
        # 运行中加载预设 → stateChanged 语义触发 _on_state（回填 connMode 等）
        win._on_state(ctrl.state)
        # 运行态约束必须压过状态回填，连接按钮仍禁用
        assert win.device_bar.connect_btn.isEnabled() is False
        assert win.device_bar.auto_btn.isEnabled() is False
    finally:
        win.close()


# ---------------- device_bar 内部仲裁单测 ----------------
def test_device_bar_connect_enabled_recompute(qt_core_app):
    bar = DeviceBar()
    try:
        # 初始 USB 模式：连接按钮可用
        assert bar.connect_btn.isEnabled() is True
        assert bar.auto_btn.isEnabled() is True
        # 运行态：强制禁用
        bar.set_running(True)
        assert bar.connect_btn.isEnabled() is False
        assert bar.auto_btn.isEnabled() is False
        # 停止态 + wifi 模式无 IP：禁用
        bar.set_running(False)
        bar.set_conn_mode("wifi")
        assert bar.connect_btn.isEnabled() is False
        # 填 IP 后：启用
        bar.ip_line.setText("192.168.1.20")
        bar._refresh_connect_state()
        assert bar.connect_btn.isEnabled() is True
    finally:
        bar.deleteLater()
