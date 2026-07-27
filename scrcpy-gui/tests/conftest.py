"""pytest 全局 fixture。

- 把 scrcpy-gui 项目根加入 ``sys.path``，使 ``import app.*`` / ``import core.*`` 可用。
- 把 ``tests/real_device`` 加入 ``sys.path``，使 ``import device_probe`` /
  ``import config_walker`` 可用（真机设施统一来源）。
- 整个测试会话只创建一个 ``QApplication``（逻辑层可单测，无需 QApplication）。
"""
import os
import sys

import pytest
from PyQt6.QtWidgets import QApplication

# 无头环境：所有 GUI 导入/测试走 offscreen 平台
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# 将 scrcpy-gui 项目根加入 sys.path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# 让 real_device 子目录可直接 import（device_probe / config_walker / 共享配置表）
REAL_DEVICE = os.path.join(ROOT, "tests", "real_device")
if REAL_DEVICE not in sys.path:
    sys.path.insert(0, REAL_DEVICE)


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "real_device: 需要真实 Android 设备，无设备时自动 skip"
    )
    config.addinivalue_line(
        "markers", "gui: GUI 端到端呈现层断言（经 AppController 完整链路）"
    )


@pytest.fixture(scope="session", autouse=True)
def qt_core_app():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def device():
    """返回一台在线设备的 serial；未连接设备则 skip（统一走 device_probe）。"""
    from device_probe import list_online_devices

    serials = list_online_devices()
    if not serials:
        pytest.skip("未检测到在线 adb 设备（需 USB 调试已授权）")
    return serials[0]
