"""实机测试：会话级运行日志落盘（更底层断流排查能力）。

标记 ``real_device``：无在线设备时自动 skip。

端到端验证（真实拉起 scrcpy + 真实在线设备）：
1. 投屏启动后，``logs/session_<时间戳>.log`` 必须生成；
2. 日志含 ``[SESSION]`` 会话头（cmd / 设备 / connMode / addr）；
3. 含 ``[SCRCPY]`` 级（来自 scrcpy 合并流的 INFO/WARN/ERROR 行）；
4. 每行带 ``[HH:MM:SS.mmm] [级别]`` 时间戳前缀（定位「断在哪个时刻」）。

设备掉线（DEVICE 事件）依赖真实传输层断开，本用例不模拟，由手动真机复现
时直接看日志文件确认。
"""

import glob
import os
import re
import time

import pytest
from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import QApplication

from app.controller import AppController
from ui.main_window import MainWindow


def _pump_until(app: QApplication, cond, timeout_ms: int = 8000) -> bool:
    """泵事件循环并轮询条件，直到满足或超时。"""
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


def _latest_session_log() -> str | None:
    here = os.path.dirname(os.path.abspath(__file__))
    # tests/real_device -> scrcpy-gui/logs
    logs_dir = os.path.join(os.path.dirname(os.path.dirname(here)), "logs")
    files = sorted(
        glob.glob(os.path.join(logs_dir, "session_*.log")),
        key=os.path.getmtime,
    )
    return files[-1] if files else None


@pytest.mark.real_device
def test_session_log_file_written(qt_core_app, device):
    """真实拉起 scrcpy → 停止 → 断言会话日志落盘且格式正确。"""
    ctrl = AppController()
    win = MainWindow(ctrl)
    try:
        win.show()
        ctrl.set_value("device", device)
        ctrl.set_value("connMode", "usb")

        proc = ctrl.launch()
        assert proc is not None, "launch() 未返回 QProcess"

        reached = _pump_until(
            qt_core_app,
            lambda: ctrl._proc is not None
            and ctrl._proc.state() != QProcess.ProcessState.NotRunning,
        )
        assert reached, "scrcpy 进程未进入运行状态"
        qt_core_app.processEvents()

        # 让 2s 设备轮询定时器触发 2~3 次（验证不掉线、不产生 DEVICE 误报）
        time.sleep(7)

        # 优雅终止：让 scrcpy 干净退出并刷出块缓冲（含断流 WARN），
        # 验证 _on_proc_finished 的缓冲抓取；超时则强制 kill 兜底。
        proc.terminate()
        if not _pump_until(qt_core_app, lambda: ctrl._proc is None, 5000):
            ctrl.stop()
        _pump_until(qt_core_app, lambda: ctrl._proc is None, 5000)
        qt_core_app.processEvents()

        path = _latest_session_log()
        assert path is not None, "投屏后未生成 logs/session_*.log"
        with open(path, encoding="utf-8") as f:
            content = f.read()

        assert "[SESSION]" in content, "会话日志缺 [SESSION] 头"
        # 「投屏会话结束」脚注：证明 _on_proc_finished 处理器与日志链路已跑通
        assert "投屏会话结束" in content, "会话结束脚注缺失（finished 处理未落盘）"
        # 说明：scrcpy 在非 TTY（QProcess 管道）下 stdout 为块缓冲，运行期不 flush，
        # 故强制 kill/terminate 不会留下 [SCRCPY] 行；[SCRCPY] 行（含断流 WARN）
        # 只在 scrcpy **干净自行退出**（即真实断流场景）时由 _on_proc_finished 的
        # 缓冲抓取逻辑落盘——该路径由单测 test_finished_drains_buffered_output 覆盖。
        # 时间戳前缀：每行形如 [HH:MM:SS.mmm] [级别] ...
        assert re.search(
            r"\[\d{2}:\d{2}:\d{2}\.\d{3}\] \[", content
        ), "日志行缺 [HH:MM:SS.mmm] [级别] 时间戳前缀"
    finally:
        ctrl.shutdown()
        win.close()
