"""L1/L2 GUI 集成测试共享脚手架。

核心目标：把「scrcpy 真实进程」替换成 ``FakeProc``（模拟 ``core.launcher._SubprocessProc``
的 QProcess 兼容接口），让所有测试**经 ``AppController.launch()`` 完整链路**驱动，
而不是直拉 ``scrcpy.exe``（那是旧 ``config_walker.py`` 的盲区）。

FakeProc 关键语义：
- 块缓冲：运行期 ``readAllStandardOutput()`` 返回空，``finished`` 触发后才一次性刷出全文
  （复现 scrcpy 非 TTY 下运行期不 flush、退出才刷出的行为，验证 ``_on_proc_finished`` drain）。
- 信号契约与 ``_SubprocessProc`` 一致：``readyReadStandardOutput`` / ``finished(int, ExitStatus)``
  / ``errorOccurred(ProcessError)``，controller 按 QProcess 契约连接，无需改动。
"""
from __future__ import annotations

import app.controller as _ctrl_mod
from PyQt6.QtCore import QObject, pyqtSignal, QProcess, QTimer


class FakeProc(QObject):
    """``_SubprocessProc`` 的可脚本化替身（不真拉起 scrcpy）。"""

    readyReadStandardOutput = pyqtSignal()
    finished = pyqtSignal(int, QProcess.ExitStatus)
    errorOccurred = pyqtSignal(QProcess.ProcessError)

    def __init__(
        self,
        out_lines=None,
        exit_code: int = 0,
        exit_status=None,
        proc_error=None,
    ) -> None:
        super().__init__()
        self._lines = list(out_lines or [])
        self._exit_code = exit_code
        self._exit_status = exit_status or (
            QProcess.ExitStatus.NormalExit if exit_code == 0
            else QProcess.ExitStatus.CrashExit
        )
        self._proc_error = proc_error  # 模拟 QProcess.errorOccurred（如 Crashed/FailedToStart）
        self._running = False
        self._finished = False

    # —— QProcess 兼容接口 ——
    def start(self, exe: str, args=None) -> None:
        self._running = True
        if self._proc_error is not None:
            # 进程级错误：发 errorOccurred（不触发 finished）
            QTimer.singleShot(0, self._emit_err)
        else:
            # 退出：下一个事件循环 tick 再发 finished，确保 controller 已 connect 信号
            QTimer.singleShot(0, self._emit_finished)

    def _emit_finished(self) -> None:
        self._running = False
        self._finished = True
        self.finished.emit(self._exit_code, self._exit_status)

    def _emit_err(self) -> None:
        self._running = False
        self._finished = True
        self.errorOccurred.emit(self._proc_error)

    def readAllStandardOutput(self):
        """块缓冲语义：运行期返回空，退出后一次性刷出并清空。"""
        if not self._finished:
            return b""
        data = ("\n".join(self._lines)).encode("utf-8", errors="replace")
        self._lines = []
        return data

    def state(self):
        return (
            QProcess.ProcessState.Running
            if self._running
            else QProcess.ProcessState.NotRunning
        )

    def kill(self) -> None:
        if not self._finished:
            self._running = False
            self._finished = True
            self.finished.emit(-1, QProcess.ExitStatus.CrashExit)

    def terminate(self) -> None:
        self.kill()


def make_fake_launch(
    calls=None,
    out_lines=None,
    exit_code: int = 0,
    exit_status=None,
    proc_error=None,
):
    """返回 ``launch_qprocess`` 替身；``calls`` 可记录传入的参数。"""
    captured = calls if calls is not None else []

    def _fake(args=None, scrcpy_path=None):
        captured.append(args)
        proc = FakeProc(
            out_lines=out_lines,
            exit_code=exit_code,
            exit_status=exit_status,
            proc_error=proc_error,
        )
        # 镜像真实 launch_qprocess：创建后立刻 start（排程 finished/error 定时器）
        proc.start(scrcpy_path or "scrcpy.exe", args)
        return proc

    return _fake


def patch_logs_dir(tmp_path) -> None:
    """把会话日志重定向到临时目录，避免污染真实 ``logs/``。"""
    _ctrl_mod._LOGS_DIR = str(tmp_path)
