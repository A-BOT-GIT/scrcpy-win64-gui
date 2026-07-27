"""T7 布局候选 B（≥断点 左右分栏）/ 候选 A（<断点 上下+底部抽屉）测试。

构造 MainWindow（offscreen QApplication），断言：
- LAYOUT_BREAKPOINT_PX 常量存在且 == 1100（唯一真源，ui 内不硬编码 1100）。
- resize ≥ 断点：进入候选 B，右栏命令/日志可见。
- resize < 断点：降级候选 A，命令/日志默认折叠为底部抽屉（不可见）。
- resizeEvent 触发 120ms 去抖定时器（拖动不频繁切换）。
- 由候选 A 回到候选 B 能恢复左右分栏。
"""

from PyQt6.QtTest import QTest

from app.signals import LAYOUT_BREAKPOINT_PX
from tests.helpers import FakeController
from ui.main_window import MainWindow


def _make_window() -> MainWindow:
    ctrl = FakeController()
    win = MainWindow(ctrl)
    win.show()
    return win


def test_breakpoint_constant_unique_source():
    # 唯一真源：常量存在且 == 1100
    assert LAYOUT_BREAKPOINT_PX == 1100


def test_layout_wide_is_split_b(qt_core_app):
    win = _make_window()
    try:
        # 初始宽度 1200 ≥ 断点，应进入候选 B
        assert win._mode_for_width(win.width()) == "B"
        win._on_debounced_resize()
        assert win._current_mode == "B"
        # 右栏命令/日志常驻且可见
        assert win._split_h.isVisible()
        assert win._split_v.isVisible() is False
        assert win.command_panel.isVisible()
        assert win.log_panel.isVisible()
        assert win._right_col.isVisible()
    finally:
        win.close()


def test_layout_narrow_is_drawer_a(qt_core_app):
    win = _make_window()
    try:
        win.resize(900, 600)
        # resizeEvent 应启动 120ms 去抖定时器（拖动不频繁切换）
        assert win._resize_timer.isActive()
        QTest.qWait(250)
        # 宽度 < 断点，降级候选 A
        assert win._current_mode == "A"
        assert win._split_v.isVisible()
        assert win._split_h.isVisible() is False
        # 底部抽屉默认折叠：命令/日志不可见
        assert win._drawer._expanded is False
        assert win.command_panel.isVisible() is False
        assert win.log_panel.isVisible() is False
    finally:
        win.close()


def test_resize_back_to_b_restores_split(qt_core_app):
    win = _make_window()
    try:
        # 先降到候选 A
        win.resize(900, 600)
        QTest.qWait(250)
        assert win._current_mode == "A"
        # 再回到候选 B
        win.resize(1200, 760)
        QTest.qWait(250)
        assert win._current_mode == "B"
        assert win.command_panel.isVisible()
        assert win.log_panel.isVisible()
        assert win._split_h.isVisible()
    finally:
        win.close()


def test_drawer_expand_reveals_panels(qt_core_app):
    win = _make_window()
    try:
        win.resize(900, 600)
        QTest.qWait(250)
        assert win._current_mode == "A"
        assert win.command_panel.isVisible() is False
        # 点击抽屉标题栏展开
        win._drawer.expand()
        assert win._drawer._expanded is True
        assert win.command_panel.isVisible()
        assert win.log_panel.isVisible()
    finally:
        win.close()
