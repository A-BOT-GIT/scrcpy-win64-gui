"""实机测试：B4/B5 同源缺陷对应的「状态→UI enabled」契约。

标记 ``real_device``：无在线设备时自动 skip（统一走 ``device`` fixture）。

与离线 ``tests/test_run_state_ui.py`` 的区别：本文件用**真实 AppController +
真实在线 Android 设备 + 真实拉起 scrcpy 进程**驱动 UI，端到端验证下面两条
在「真机 + 真进程 + 真状态机」组合下依然成立：

- **B5（初始态同步）**
  * ``test_initial_idle_ui_real_device``：构造 MainWindow（不启动）即断言
    初始 idle 契约：停止按钮禁用 / 启动可用 / 设备栏连接·一键投屏可用 /
    预设下拉可用（默认 wifiOpt=False）。
  * ``test_wifi_opt_true_initial_disables_preset_real_device``：在构造 UI 前把
    权威 state 的 ``wifiOpt`` 置 True（模拟持久化/预设回填的初始态），构造后
    断言预设下拉被禁用；再切回 False 并触发一次 ``_on_state`` 应恢复可用。

- **B4（运行中加载预设不点亮连接按钮）**
  * ``test_loading_preset_while_running_keeps_connect_disabled_real_device``：
    真实拉起 scrcpy → 运行态建立后设备栏连接/一键投屏本就禁用 → 模拟「投屏
    运行中加载预设」触发 ``_on_state``（即状态回填路径）→ 断言连接/一键投屏
    **仍**禁用，不被覆盖回来。
"""

import time

import pytest
from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import QApplication

from app.controller import AppController
from ui.main_window import MainWindow


def _pump_until(app: QApplication, cond, timeout_ms: int = 5000) -> bool:
    """泵事件循环并轮询条件，直到满足或超时。

    用于替代对同线程同步信号不可靠的 ``QSignalSpy.wait()``。
    """
    step = 0.1
    elapsed = 0.0
    limit = timeout_ms / 1000.0
    while elapsed < limit:
        app.processEvents()
        if cond():
            return True
        time.sleep(step)
        elapsed += step
    return cond()


@pytest.mark.real_device
def test_initial_idle_ui_real_device(qt_core_app, device):
    """构造即同步：未启动投屏时，初始 idle 契约必须成立（覆盖 B5 初始态）。"""
    ctrl = AppController()
    win = MainWindow(ctrl)
    try:
        win.show()
        ctrl.set_value("device", device)
        ctrl.set_value("connMode", "usb")
        qt_core_app.processEvents()

        # 初始停止态
        assert win.stop_btn.isEnabled() is False, "初始态停止按钮应禁用"
        assert win.launch_btn.isEnabled() is True, "初始态启动按钮应可用"

        # 未运行 → 设备栏连接 / 一键无线投屏可用（USB 模式、IP 无关）
        assert win.device_bar.connect_btn.isEnabled() is True, (
            "初始 idle 态：无线连接按钮应可用"
        )
        assert win.device_bar.auto_btn.isEnabled() is True, (
            "初始 idle 态：一键无线投屏按钮应可用"
        )

        # 默认 wifiOpt=False → 预设下拉可用
        assert win.preset_panel._combo.isEnabled() is True, (
            "初始 wifiOpt=False 时预设下拉应可用"
        )
    finally:
        ctrl.shutdown()
        win.close()


@pytest.mark.real_device
def test_wifi_opt_true_initial_disables_preset_real_device(qt_core_app, device):
    """构造前把 wifiOpt 置 True（模拟初始持久化态），构造后预设下拉必须禁用（B5）。"""
    ctrl = AppController()
    # 在 MainWindow 构造读取 state 之前注入初始 wifiOpt=True
    ctrl.state["wifiOpt"] = True
    win = MainWindow(ctrl)
    try:
        win.show()
        ctrl.set_value("device", device)
        qt_core_app.processEvents()

        # 构造即同步：初始 wifiOpt=True → 预设下拉禁用
        assert win.preset_panel._combo.isEnabled() is False, (
            "初始 wifiOpt=True 时预设下拉应被禁用"
        )

        # 切回 False 并触发状态回填 → 预设下拉恢复可用
        ctrl.state["wifiOpt"] = False
        win._on_state(ctrl.state)
        qt_core_app.processEvents()
        assert win.preset_panel._combo.isEnabled() is True, (
            "wifiOpt 切回 False 后预设下拉应恢复可用"
        )
    finally:
        ctrl.shutdown()
        win.close()


@pytest.mark.real_device
def test_loading_preset_while_running_keeps_connect_disabled_real_device(
    qt_core_app, device
):
    """投屏运行中加载预设：设备栏连接/一键投屏按钮必须保持禁用（B4 修复契约）。"""
    ctrl = AppController()
    win = MainWindow(ctrl)
    try:
        win.show()
        ctrl.set_value("device", device)
        ctrl.set_value("connMode", "usb")

        # 1) 真实启动 scrcpy
        proc = ctrl.launch()
        assert proc is not None, "launch() 未返回 QProcess"

        # 等待进程进入运行状态
        reached = _pump_until(
            qt_core_app,
            lambda: ctrl._proc is not None
            and ctrl._proc.state() != QProcess.ProcessState.NotRunning,
        )
        assert reached, "scrcpy 进程未进入运行状态"
        qt_core_app.processEvents()

        # 2) 运行态下设备栏连接 / 一键投屏必须禁用（与停止按钮形成互锁）
        assert win.device_bar.connect_btn.isEnabled() is False, (
            "投屏运行时无线连接按钮应禁用"
        )
        assert win.device_bar.auto_btn.isEnabled() is False, (
            "投屏运行时一键无线投屏按钮应禁用"
        )
        assert win.stop_btn.isEnabled() is True, "投屏运行时停止按钮应可点"

        # 3) 模拟「投屏运行中加载预设」——触发状态回填路径（_on_state）
        st = dict(ctrl.state)
        st["preset_name"] = "demo_while_running"
        win._on_state(st)
        qt_core_app.processEvents()

        # 4) 关键断言（B4）：连接/一键投屏仍禁用，不被状态回填覆盖回来
        assert win.device_bar.connect_btn.isEnabled() is False, (
            "投屏运行中加载预设后，无线连接按钮仍应禁用（B4 契约）"
        )
        assert win.device_bar.auto_btn.isEnabled() is False, (
            "投屏运行中加载预设后，一键无线投屏按钮仍应禁用（B4 契约）"
        )
        assert win.stop_btn.isEnabled() is True, (
            "投屏运行中加载预设后，停止按钮仍应可点"
        )
    finally:
        ctrl.shutdown()
        win.close()
