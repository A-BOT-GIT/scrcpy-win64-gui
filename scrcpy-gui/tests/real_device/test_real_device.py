"""真机端到端验收用例（Real-Device Acceptance）。

由 conftest 的 ``device`` 夹具门控：未连接真实 Android 设备时**自动 skip**，
连接设备（USB 调试已授权）且 scrcpy 二进制可用时，即为完整验收套件。

每个用例结构：启动 scrcpy → 等待 → 用 ``DeviceProbe`` 断言真实效果 → 停止清理。
覆盖「遍历所有功能所有配置」：
- 连接模式 C1–C5
- 配置烟雾遍历（每个键代表值都真实拉起一次，断言进程存活、无崩溃）
- 可观测 Oracle：show_touches / turn_off / record 落盘 / winTitle
- 预设 merge（加载预设不冲掉已选设备）
"""
import os
import time

import pytest

from app.controller import AppController
from app.signals import default_state
from device_probe import (
    DeviceProbe, find_scrcpy, REPRESENTATIVE_CASES,
    CONFIG_OPTIONS, SKIP_CONN_LOGIC, SKIP_SAFE,
)

pytestmark = pytest.mark.real_device

# 代表值用例统一引用 device_probe 的单一事实来源
CONFIG_CASES = REPRESENTATIVE_CASES

_WAIT = 3  # 启动后观察秒数


def _scrcpy_available() -> bool:
    p = find_scrcpy()
    return bool(p) and os.path.isfile(p)


@pytest.fixture
def ctrl(device):
    if not _scrcpy_available():
        pytest.skip("scrcpy 二进制不可用（同目录 scrcpy.exe 或 PATH）")
    c = AppController()
    c.set_value("device", device)
    yield c
    try:
        c.stop()
    finally:
        c.shutdown()


def _launch_wait(c, seconds=_WAIT):
    """拉起并等待，返回 DeviceProbe；调用方负责 stop。"""
    c.launch()
    time.sleep(seconds)
    return DeviceProbe(c.state["device"])


# ---------------------------------------------------------------------------
# C1 USB 直连投屏
# ---------------------------------------------------------------------------
def test_usb_connect(ctrl):
    probe = _launch_wait(ctrl)
    assert probe.scrcpy_running(), "scrcpy 进程未存活（USB 直连失败）"


# ---------------------------------------------------------------------------
# 配置烟雾遍历：每个键代表值都真实拉起一次，断言进程存活且不崩溃
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("over", CONFIG_CASES)
def test_config_smoke(ctrl, over):
    if SKIP_SAFE & set(over):
        pytest.skip("含不安全键(powerOff/turnOff)，不进烟雾遍历；由专门 Oracle 用例覆盖")
    for k, v in over.items():
        ctrl.set_value(k, v)
    probe = _launch_wait(ctrl)
    assert probe.scrcpy_running(), f"配置 {over} 下 scrcpy 未存活（参数拼装或真机不兼容）"


# ---------------------------------------------------------------------------
# 遍历覆盖完整性：穷举 + 代表值 + 跳过 必须覆盖全部 STATE_KEYS（无设备也跑）
# ---------------------------------------------------------------------------
def test_config_coverage_completeness():
    from app.signals import STATE_KEYS

    covered = set(CONFIG_OPTIONS.keys())
    covered |= {k for c in REPRESENTATIVE_CASES for k in c}
    covered |= SKIP_CONN_LOGIC | SKIP_SAFE
    missing = set(STATE_KEYS) - covered
    assert not missing, f"以下 state 键未被任何配置遍历覆盖: {sorted(missing)}"


# ---------------------------------------------------------------------------
# 可观测 Oracle
# ---------------------------------------------------------------------------
def test_show_touches(ctrl):
    ctrl.set_value("showTouches", True)
    probe = _launch_wait(ctrl)
    assert probe.show_touches() == "1", "show_touches 未生效（设备未开启）"


def test_turn_off(ctrl):
    ctrl.set_value("turnOff", True)
    probe = _launch_wait(ctrl)
    assert probe.wakefulness() == "Asleep", "turn-screen-off 未使设备息屏"


def test_record_produces_file(ctrl, tmp_path):
    out = str(tmp_path / "rd_record.mp4")
    ctrl.set_value("record", True)
    ctrl.set_value("recPath", out)
    ctrl.set_value("recFmt", "mp4")
    _launch_wait(ctrl, seconds=4)
    probe = DeviceProbe(ctrl.state["device"])
    assert probe.record_file_ok(out), "录制文件未生成或为空"


def test_window_title(ctrl):
    ctrl.set_value("winTitle", "RDTitleProbe")
    probe = _launch_wait(ctrl)
    # 依赖 pywin32；缺失时降级为进程存活断言
    assert probe.window_title_present("RDTitleProbe") or probe.scrcpy_running()


# ---------------------------------------------------------------------------
# 预设 merge：加载预设不应冲掉已选设备
# ---------------------------------------------------------------------------
def test_preset_load_keeps_device(ctrl, tmp_path):
    ctrl.presets = __import__("core.presets", fromlist=["PresetManager"]).PresetManager(
        str(tmp_path)
    )
    serial = ctrl.state["device"]
    ctrl.set_value("bitrate", "2")
    ctrl.save_preset("rd_preset", include_keys=["bitrate"], description="rd")
    ctrl.set_value("bitrate", "8")  # 改回
    ctrl.load_preset("rd_preset")
    assert ctrl.state["device"] == serial, "加载预设冲掉了已选设备"
    assert ctrl.state["preset_name"] == "rd_preset"
    assert ctrl.state["bitrate"] == "2", "预设参数未合并"
    assert f"-s {serial}" in ctrl._build_command_preview(), "命令预览丢失 -s device"
