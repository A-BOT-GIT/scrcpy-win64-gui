"""ConnectionStateMachine 5 态迁移与 stateChanged 发射测试。"""
from PyQt6.QtTest import QSignalSpy

from app.connection_fsm import ConnectionStateMachine
from app.signals import ConnState


def test_initial_state_is_idle(qt_core_app):
    fsm = ConnectionStateMachine()
    assert fsm.current == ConnState.IDLE


def test_to_tcpip(qt_core_app):
    fsm = ConnectionStateMachine()
    spy = QSignalSpy(fsm.stateChanged)
    fsm.to_tcpip("启用无线")
    assert fsm.current == ConnState.TCPIP
    assert len(spy) == 1
    assert spy[0][0] == "tcpip"
    assert spy[0][1] == "启用无线"


def test_to_connecting(qt_core_app):
    fsm = ConnectionStateMachine()
    spy = QSignalSpy(fsm.stateChanged)
    fsm.to_connecting()
    assert fsm.current == ConnState.CONNECTING
    assert len(spy) == 1
    assert spy[0][0] == "connecting"
    assert spy[0][1] == ""


def test_to_ready(qt_core_app):
    fsm = ConnectionStateMachine()
    spy = QSignalSpy(fsm.stateChanged)
    fsm.to_ready("ok")
    assert fsm.current == ConnState.READY
    assert len(spy) == 1
    assert spy[0][0] == "ready"
    assert spy[0][1] == "ok"


def test_to_failed(qt_core_app):
    fsm = ConnectionStateMachine()
    spy = QSignalSpy(fsm.stateChanged)
    fsm.to_failed("boom")
    assert fsm.current == ConnState.FAILED
    assert len(spy) == 1
    assert spy[0][0] == "failed"
    assert spy[0][1] == "boom"


def test_reset(qt_core_app):
    fsm = ConnectionStateMachine()
    fsm.to_failed("x")
    assert fsm.current == ConnState.FAILED
    spy = QSignalSpy(fsm.stateChanged)
    fsm.reset()
    assert fsm.current == ConnState.IDLE
    assert len(spy) == 1
    assert spy[0][0] == "idle"
    assert spy[0][1] == ""
