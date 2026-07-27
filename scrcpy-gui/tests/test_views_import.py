"""T4 视图层导入冒烟测试（仅 import，不实例化任何 QWidget）。

与 tests/conftest.py 的 session 级 QCoreApplication 兼容：不构造任何控件，
避免在无头 / 无事件循环的收集阶段触发 GUI 依赖导致崩溃或挂死。
"""

import inspect

from app.controller import AppController
from ui.device_bar import DeviceBar
from ui.command_panel import CommandPanel
from ui.log_panel import LogPanel
from ui.main_window import MainWindow
from ui.tabs import (
    AudioTab,
    ControlTab,
    DisplayTab,
    RecordTab,
    VideoTab,
    WindowTab,
)
from ui.tabs.base_tab import BaseTab


def test_tabs_importable():
    for cls in (DisplayTab, VideoTab, AudioTab, ControlTab, RecordTab, WindowTab):
        assert inspect.isclass(cls)


def test_view_symbols_importable():
    for cls in (BaseTab, DeviceBar, CommandPanel, LogPanel, MainWindow):
        assert inspect.isclass(cls)


def test_mainwindow_accepts_controller():
    sig = inspect.signature(MainWindow.__init__)
    assert "controller" in sig.parameters
