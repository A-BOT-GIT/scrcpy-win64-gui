"""AppController 单元测试：state 更新、命令预览、异步 worker 编排、日志解析。

验证要点（T3 验收红线）：
- set_value 更新 state 并 emit commandChanged。
- refresh_devices / connect_wireless / back_to_usb 全部走 AdbWorker 子线程
  （不在主线程同步执行），finished 信号回传主线程并更新 fsm / emit。
- 日志 fps/码率正则解析生效。
- launch / stop 经 QProcess 异步。
全部用例仅依赖 QCoreApplication（无 GUI / 无显示器）。
"""
import threading
from unittest.mock import patch, MagicMock

import pytest
from PyQt6.QtTest import QSignalSpy

import core.adb as adb
from app.controller import AppController
from app.signals import ConnState


@pytest.fixture
def ctrl():
    c = AppController()
    yield c
    c.shutdown()


def test_set_value_updates_state_and_emits(ctrl):
    spy = QSignalSpy(ctrl.commandChanged)
    ctrl.set_value("bitrate", "12M")
    assert ctrl.state["bitrate"] == "12M"
    assert len(spy) == 1
    assert "12M" in spy[0][0]


def test_load_preset_merges_params_keeps_connection(ctrl, tmp_path):
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    # 旧整态式保存（含连接键，应被剥离）
    pm.save("demo", {"bitrate": "8M", "device": "xyz", "preset_name": "demo"})
    ctrl.presets = pm

    spy_state = QSignalSpy(ctrl.stateChanged)
    spy_cmd = QSignalSpy(ctrl.commandChanged)
    # 模拟用户已选设备 + 连接模式
    ctrl.state["device"] = "mydevice"
    ctrl.state["connMode"] = "usb"
    ctrl.load_preset("demo")
    assert len(spy_state) == 1
    assert len(spy_cmd) == 1
    assert ctrl.state["bitrate"] == "8M"          # 参数合并进来
    assert ctrl.state["device"] == "mydevice"     # 连接键不受影响（merge 关键修复）
    assert ctrl.state["connMode"] == "usb"
    assert ctrl.state["preset_name"] == "demo"
    # 深拷贝：修改内存 state 不影响磁盘上的预设
    ctrl.state["bitrate"] = "99M"
    assert pm.load("demo")["params"]["bitrate"] == "8M"


def test_save_preset_only_includes_checked_keys(ctrl, tmp_path):
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    ctrl.state["bitrate"] = "8M"
    ctrl.state["vcodec"] = "h265"
    ctrl.state["device"] = "abc"  # 连接键不应被保存
    ctrl.save_preset("p", include_keys=["bitrate", "vcodec"], description="高清")
    rec = pm.load("p")
    assert rec["params"] == {"bitrate": "8M", "vcodec": "h265"}
    assert "device" not in rec["params"]
    assert rec["meta"]["description"] == "高清"


def test_delete_preset_clears_active_name(ctrl, tmp_path):
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    pm.save("p", {"bitrate": "8M"})
    ctrl.state["preset_name"] = "p"
    spy = QSignalSpy(ctrl.stateChanged)
    ctrl.delete_preset("p")
    assert "p" not in pm.list()
    assert ctrl.state["preset_name"] == ""
    assert len(spy) == 1


def test_load_preset_missing_emits_error(ctrl, tmp_path):
    from core.presets import PresetManager

    ctrl.presets = PresetManager(str(tmp_path))
    spy = QSignalSpy(ctrl.errorOccurred)
    ctrl.load_preset("nope")
    assert len(spy) == 1
    # state 未被替换（仍为默认）
    assert ctrl.state["bitrate"] == ""


def _assert_async_off_main_thread(patch_target, call, spy, retval=(0, "", ""), wait_ms=5000):
    """断言 call() 触发的 adb 工作确实发生在子线程（非主线程同步执行）。

    ``retval`` 为 ``core.adb`` 对应函数的返回值形状：
    - list_devices -> (devices_list, err)
    - tcpip/connect/usb -> (code, out, err)
    """
    main_tid = threading.get_ident()
    captured = {}

    def fake(*args, **kwargs):
        captured["tid"] = threading.get_ident()
        return retval

    with patch(patch_target, side_effect=fake):
        call()
        assert spy.wait(wait_ms)
    assert captured.get("tid") != main_tid, "adb 调用不应在主线程同步执行"


def test_refresh_devices_async(ctrl):
    spy = QSignalSpy(ctrl.devicesChanged)
    _assert_async_off_main_thread(
        "core.adb.list_devices", ctrl.refresh_devices, spy, retval=([], "")
    )
    # 结果已回传主线程：(devices 列表, err)
    assert spy[0][0] == []
    assert spy[0][1] == ""


def test_connect_wireless_async_reaches_ready(ctrl):
    ctrl.state["ip"] = "192.168.1.20"
    ctrl.state["port"] = "5555"
    ctrl.state["device"] = "abc"
    spy = QSignalSpy(ctrl.connStateChanged)
    with patch("core.adb.tcpip", return_value=(0, "", ""), ), patch(
        "core.adb.connect", return_value=(0, "", "")
    ), patch("core.adb.list_devices", return_value=([], "")):
        ctrl.connect_wireless()
        assert spy.wait(5000)
    assert ctrl.fsm.current == ConnState.READY
    assert spy[0][0] == "abc"
    assert spy[0][1] == "ready"


def test_connect_wireless_failure_emits_error(ctrl):
    ctrl.state["ip"] = "192.168.1.20"
    ctrl.state["port"] = "5555"
    spy = QSignalSpy(ctrl.errorOccurred)
    with patch("core.adb.tcpip", return_value=(1, "", "fail tcpip")), patch(
        "core.adb.list_devices", return_value=([], "")
    ):
        ctrl.connect_wireless()
        assert spy.wait(5000)
    assert ctrl.fsm.current == ConnState.FAILED
    assert spy[0][0] == "无线连接失败"


def test_back_to_usb_async(ctrl):
    spy = QSignalSpy(ctrl.connStateChanged)
    with patch("core.adb.usb", return_value=(0, "", "")), patch(
        "core.adb.list_devices", return_value=([], "")
    ):
        ctrl.back_to_usb()
        assert spy.wait(5000)
    assert ctrl.fsm.current == ConnState.IDLE
    assert spy[0][1] == "idle"


def test_parse_log_fps_br(ctrl):
    spy = QSignalSpy(ctrl.runStateChanged)
    fps, br = ctrl._parse_log("Info: video 8.00 Mbps (60 fps)")
    assert br == "8.00"
    assert fps == "60"
    assert len(spy) == 1
    assert spy[0][0] is True
    assert spy[0][1] == "60"
    assert spy[0][2] == "8.00"


def test_parse_log_no_match(ctrl):
    spy = QSignalSpy(ctrl.runStateChanged)
    fps, br = ctrl._parse_log("ordinary log line")
    assert fps == ""
    assert br == ""
    assert len(spy) == 0


def test_launch_emits_running(ctrl, monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr("app.controller.launch_qprocess", lambda args: fake)
    spy = QSignalSpy(ctrl.runStateChanged)
    proc = ctrl.launch()
    assert proc is fake
    assert len(spy) == 1
    assert spy[0][0] is True


def test_stop_emits_stopped(ctrl, monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr("app.controller.launch_qprocess", lambda args: fake)
    ctrl.launch()
    spy = QSignalSpy(ctrl.runStateChanged)
    ctrl.stop()
    assert len(spy) == 1
    assert spy[0][0] is False


def test_load_preset_resets_uncontained_keys_to_default(ctrl, tmp_path):
    """纯净覆盖：预设未包含的字段回到 default_state()，而非残留上值/手动值。"""
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    ctrl.state["vcodec"] = "h265"
    ctrl.state["bitrate"] = "8M"
    pm.save("demo", {"bitrate": "4M"})  # 预设只含 bitrate
    ctrl.load_preset("demo")
    assert ctrl.state["bitrate"] == "4M"        # 预设覆盖
    assert ctrl.state["vcodec"] == ""           # 未含字段回到默认，不残留 h265
    assert ctrl.state["preset_name"] == "demo"


def test_update_preset_keeps_original_values(ctrl, tmp_path):
    """编辑既有预设默认保留原参数值：只改描述/范围，不覆盖参数为当前界面。"""
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    pm.save("p", {"bitrate": "8M", "vcodec": "h265"})
    ctrl.state["bitrate"] = "99M"
    ctrl.state["vcodec"] = "vp9"
    ctrl.update_preset("p", ["bitrate", "vcodec"], "新描述")  # from_current 默认 False
    rec = pm.load("p")
    assert rec["params"]["bitrate"] == "8M"     # 原值保留，污染被阻断
    assert rec["params"]["vcodec"] == "h265"
    assert rec["meta"]["description"] == "新描述"


def test_load_preset_emits_soft_warning_for_env_keys(ctrl, tmp_path):
    """加载含跨设备字段（displayId/recPath）的预设应发软提示，且不阻断加载。"""
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    pm.save("demo", {"bitrate": "4M", "displayId": "1", "recPath": "/tmp/x.mp4"})
    spy = QSignalSpy(ctrl.statusMessage)
    ctrl.load_preset("demo")
    assert ctrl.state["bitrate"] == "4M"        # 正常加载
    assert ctrl.state["preset_name"] == "demo"
    assert len(spy) == 1
    msg = spy[0][0]
    assert "displayId" in msg and "recPath" in msg  # 两个跨设备字段都提示


def test_load_preset_no_soft_warning_when_clean(ctrl, tmp_path):
    """纯配置预设（无跨设备字段）加载时不发软提示。"""
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    pm.save("demo", {"bitrate": "4M", "vcodec": "h265"})
    spy = QSignalSpy(ctrl.statusMessage)
    ctrl.load_preset("demo")
    # 加载过程中不应因环境字段产生软提示（其他 statusMessage 可能来自别处，
    # 故只断言本次不含 displayId/recPath 的提示）
    for call in spy:
        assert "displayId" not in call[0] and "recPath" not in call[0]


def test_update_preset_from_current_overrides(ctrl, tmp_path):
    """from_current=True：用当前界面配置覆盖预设参数。"""
    from core.presets import PresetManager

    pm = PresetManager(str(tmp_path))
    ctrl.presets = pm
    pm.save("p", {"bitrate": "8M"})
    ctrl.state["bitrate"] = "99M"
    ctrl.update_preset("p", ["bitrate"], "覆盖描述", from_current=True)
    rec = pm.load("p")
    assert rec["params"]["bitrate"] == "99M"    # 取当前界面值
    assert rec["meta"]["description"] == "覆盖描述"
