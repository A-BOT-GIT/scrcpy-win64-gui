"""实机测试：停止按钮真实停止 scrcpy 投屏。

标记 ``real_device``：无在线设备时自动 skip（统一走 ``device`` fixture）。

流程（端到端，连接真实 Android 设备）：
1. 真实拉起 scrcpy（USB 模式，指定在线 serial）；
2. 断言运行态建立后，**停止按钮应变为可点击**（这是本次实机测试要验证的核心契约）；
3. 模拟用户点击「停止 ■」按钮；
4. 断言 scrcpy 进程被真正终止、UI 回到「已停止」态、停止按钮恢复禁用、启动按钮恢复可用。

该用例能直接暴露「停止按钮在投屏运行时永远 disabled、无法点击停止」的 UI 状态同步缺陷。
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
def test_stop_button_stops_running_scrcpy(qt_core_app, device):
    ctrl = AppController()
    win = MainWindow(ctrl)
    try:
        win.show()
        ctrl.set_value("device", device)
        ctrl.set_value("connMode", "usb")

        # 1) 真实启动 scrcpy
        proc = ctrl.launch()
        assert proc is not None, "launch() 未返回 QProcess"

        # 等待进程进入运行状态（泵事件，确保 runStateChanged(True) 已分发到 _on_run_state）
        reached = _pump_until(
            qt_core_app,
            lambda: ctrl._proc is not None
            and ctrl._proc.state() != QProcess.ProcessState.NotRunning,
        )
        assert reached, "scrcpy 进程未进入运行状态"
        qt_core_app.processEvents()

        # 2) 核心契约：投屏运行时停止按钮必须可点击（暴露 bug：始终 disabled）
        assert win.stop_btn.isEnabled(), (
            "停止按钮在投屏运行时仍为禁用，用户无法点击停止"
        )

        # 3) 模拟用户点击「停止 ■」
        win.stop_btn.click()

        # 4) 等待进程被真正终止
        killed = _pump_until(
            qt_core_app, lambda: proc.state() == QProcess.ProcessState.NotRunning
        )
        assert killed, "点击停止后 scrcpy 进程仍在运行（未被 kill）"

        # 5) UI 回到停止态
        qt_core_app.processEvents()
        assert win.status_label.text() == "已停止"
        assert win.stop_btn.isEnabled() is False, "停止后停止按钮应恢复禁用"
        assert win.launch_btn.isEnabled() is True, "停止后启动按钮应恢复可用"
    finally:
        ctrl.shutdown()
        win.close()
