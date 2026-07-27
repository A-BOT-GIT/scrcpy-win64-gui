"""T6 测试：StatusBanner 顶部红条（保活 ≥3s + 查看日志信号）。"""

from PyQt6.QtTest import QTest

from ui.status_banner import StatusBanner


def test_show_error_visible_and_content(qt_core_app):
    banner = StatusBanner()
    banner.show_error("连接失败", "adb 未找到")
    assert banner.isVisible()
    assert banner._title.text() == "连接失败"
    assert banner._detail.text() == "adb 未找到"
    banner.hide()


def test_lock_within_3s(qt_core_app):
    banner = StatusBanner()
    banner.show_error("t", "d")
    QTest.qWait(100)
    banner._on_close_clicked()  # 锁定期内点击关闭应无效
    assert banner.isVisible()
    banner.hide()


def test_unlock_after_3s(qt_core_app):
    banner = StatusBanner()
    banner.show_error("t", "d")
    QTest.qWait(3200)
    banner._on_close_clicked()
    assert not banner.isVisible()


def test_log_requested(qt_core_app):
    banner = StatusBanner()
    received = []
    banner.logRequested.connect(lambda: received.append(True))
    banner.show_error("t", "d")
    banner._log_btn.click()
    assert received
    banner.hide()


def test_hide(qt_core_app):
    banner = StatusBanner()
    banner.show_error("t", "d")
    banner.hide()
    assert not banner.isVisible()
