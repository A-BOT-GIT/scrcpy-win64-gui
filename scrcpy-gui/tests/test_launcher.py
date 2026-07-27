"""launcher.launch_qprocess 的单元测试。

重点：Windows 下必须用 CREATE_NO_WINDOW 启动 scrcpy（console 子系统），
否则从 --windowed GUI 拉起时 Windows 会分配 conhost 黑框（"后台一直闪"的真凶）。

PyQt6 未暴露 QProcess.setCreateProcessArgumentsModifier（依赖 C++ std::function，
SIP 无法绑定），故实现改为 subprocess.Popen（win32 带 CREATE_NO_WINDOW），
并用 _SubprocessProc 包装成 QProcess 兼容接口供 controller 使用。
"""

import sys

import pytest

from core import launcher
from core.launcher import _SubprocessProc

# 记录最近一次 Popen 实例 / creationflags（验证 win32 CREATE_NO_WINDOW）
_LAST_POPEN: dict = {}
_LAST_FLAGS: dict = {}


class _FakePopen:
    """捕获 Popen 的 cmd / kwargs，不真拉起进程。"""

    def __init__(self, cmd, **kw):
        self.cmd = cmd
        self.kw = kw
        _LAST_POPEN["inst"] = self
        _LAST_FLAGS["flags"] = kw.get("creationflags", 0)
        self.stdout = None

    def wait(self):
        return 0

    def kill(self):
        pass

    def terminate(self):
        pass


def _patch(monkeypatch):
    monkeypatch.setattr(launcher, "find_scrcpy", lambda: "scrcpy.exe")
    monkeypatch.setattr(launcher.subprocess, "Popen", _FakePopen)


def test_launch_qprocess_returns_compat_process(monkeypatch):
    """返回 _SubprocessProc 兼容对象，且正确拼接 scrcpy 命令 + 合并流。"""
    _patch(monkeypatch)
    proc = launcher.launch_qprocess(["-s", "x"])
    assert isinstance(proc, _SubprocessProc)
    popen = _LAST_POPEN["inst"]
    assert popen.cmd[0] == "scrcpy.exe"
    assert popen.cmd[1:] == ["-s", "x"]
    # stderr 合并到 stdout（等价 QProcess MergedChannels）
    assert popen.kw.get("stderr") is launcher.subprocess.STDOUT


def test_launch_qprocess_no_window_on_win(monkeypatch):
    if sys.platform != "win32":
        pytest.skip("windows-only assertion")
    _patch(monkeypatch)
    launcher.launch_qprocess(["-s", "x"])
    assert (_LAST_FLAGS["flags"] & 0x08000000) == 0x08000000


def test_launch_qprocess_no_no_window_off_win(monkeypatch):
    if sys.platform == "win32":
        pytest.skip("windows-only skip")
    _patch(monkeypatch)
    launcher.launch_qprocess(["-s", "x"])
    assert (_LAST_FLAGS["flags"] & 0x08000000) == 0
