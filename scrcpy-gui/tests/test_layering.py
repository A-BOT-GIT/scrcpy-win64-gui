"""redesign 后分层测试：基础/专家卡片。

旧模型：每个 Tab 内含 expert_group，自行显隐。
新模型（去 Tab 平铺）：Video/Record 为基础层卡片，Audio/Control/Window/
Display 为专家层卡片；是否可见由 MainWindow 控制（card.setVisible），
卡片自身 set_expert_mode 为兼容空操作（无 expert_group 属性）。

本测试验证：导入正常、各卡片无内部 expert_group（分层由 MainWindow 负责）、
collect_state() 在 set_expert_mode 前后保持一致。使用 qt_core_app 不构造 GUI 窗口。
"""

from PyQt6.QtTest import QTest

from ui.tabs import (
    AudioTab,
    ControlTab,
    DisplayTab,
    RecordTab,
    VideoTab,
    WindowTab,
)

# 基础层卡片 / 专家层卡片（分层由 MainWindow 控制可见性）
BASIC_CARDS = [VideoTab, RecordTab]
EXPERT_CARDS = [AudioTab, ControlTab, WindowTab, DisplayTab]
ALL_CARDS = BASIC_CARDS + EXPERT_CARDS


def test_cards_importable(qt_core_app):
    for cls in ALL_CARDS:
        tab = cls()
        QTest.qWait(10)
        # redesign 后卡片自身不再含 expert_group（专家项已并入卡片主体，
        # 整卡可见性由 MainWindow 统一控制）
        assert not hasattr(tab, "expert_group"), f"{cls.__name__} 不应含 expert_group"


def test_set_expert_mode_noop(qt_core_app):
    """set_expert_mode 对无 expert_group 的卡片为兼容空操作，不抛异常。"""
    for cls in ALL_CARDS:
        tab = cls()
        tab.set_expert_mode(True)
        tab.set_expert_mode(False)


def test_state_unchanged_after_layer(qt_core_app):
    """切层只改显隐，不改 state 值；collect_state 前后一致。"""
    for cls in ALL_CARDS:
        tab = cls()
        before = tab.collect_state()
        tab.set_expert_mode(True)
        after = tab.collect_state()
        assert before == after, f"{cls.__name__} 切层后 collect_state 应一致"
        tab.set_expert_mode(False)
        assert tab.collect_state() == before


def test_basic_cards_present():
    """基础层卡片（画质/录制）应存在且为 BaseTab 子类。"""
    for cls in BASIC_CARDS:
        assert issubclass(cls, VideoTab.__bases__[0])
