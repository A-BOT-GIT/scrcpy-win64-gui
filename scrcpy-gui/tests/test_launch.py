"""launch() 生命周期与健壮性回归（不真拉起 scrcpy 二进制）。

通过 monkeypatch ``app.controller.launch_qprocess`` 注入假 QProcess，
验证真实 ``AppController.launch()`` 的逻辑：
- 连续两次 launch() 不崩溃、第二次先 kill 第一次（无孤儿进程）；
- launch_qprocess 返回 None 时 launch() 不抛异常、改发 errorOccurred；
- 正常 launch() 后 self._proc 为有效 QProcess 且信号已连接。
"""
import sys
from unittest import mock

import pytest
from PyQt6.QtCore import QProcess
from PyQt6.QtWidgets import QApplication

from app.controller import AppController


class _FakeProc(QProcess):
    """不真拉起进程的假 QProcess：模拟「start 即运行、kill 即退出」。

    注意：PyQt6 的 ``QProcess.start`` 是重载方法，Python 层覆写
    未必被调用，故这里**不覆写 start**，改为「实例创建即视为已
    start 并处于 Running」，``kill()`` 置位后 ``state()`` 回报
    NotRunning——足以验证 controller 的进程生命周期管理逻辑。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._killed = False

    def kill(self):
        self._killed = True

    def state(self):
        if self._killed:
            return QProcess.ProcessState.NotRunning
        return QProcess.ProcessState.Running


@pytest.fixture
def app():
    a = QApplication.instance() or QApplication(sys.argv)
    yield a


def _fake_factory(created):
    def _factory(args=None, scrcpy_path=None):
        p = _FakeProc()
        created.append(p)
        return p

    return _factory


def test_launch_twice_kills_previous(app):
    """连续两次 launch()：第二次应先 kill 第一次，不崩溃、无孤儿进程。"""
    created = []
    c = AppController()
    with mock.patch(
        "app.controller.launch_qprocess", side_effect=_fake_factory(created)
    ):
        p1 = c.launch()
        assert p1 is not None
        assert c._proc is p1
        assert p1.state() == QProcess.ProcessState.Running

        p2 = c.launch()
        assert p2 is not None
        assert p2 is not p1
        assert c._proc is p2
        # 第一次进程已被 kill（无孤儿）
        assert p1._killed is True
    c.shutdown()


def test_launch_none_emits_error(app):
    """launch_qprocess 返回 None 时：launch() 不抛异常、改发 errorOccurred。"""
    c = AppController()
    errors = []
    c.errorOccurred.connect(lambda t, d: errors.append((t, d)))
    states = []
    c.runStateChanged.connect(lambda r, f, b: states.append(r))
    with mock.patch("app.controller.launch_qprocess", return_value=None):
        # 不得抛 AttributeError
        result = c.launch()
    assert result is None
    assert errors, "应发射 errorOccurred"
    assert errors[0][0] == "启动失败"
    assert states and states[-1] is False
    c.shutdown()


def test_launch_connects_signals(app):
    """正常 launch() 后：self._proc 有效且 readyReadStandardOutput/finished 已连接。"""
    created = []
    c = AppController()
    with mock.patch(
        "app.controller.launch_qprocess", side_effect=_fake_factory(created)
    ):
        p = c.launch()
    assert p is not None
    assert c._proc is p
    # 信号连接检查
    assert p.receivers(p.readyReadStandardOutput) > 0
    assert p.receivers(p.finished) > 0
    c.shutdown()
