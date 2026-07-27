"""L2 真机 GUI 端到端套件（经 AppController.launch() 完整链路 + 真实 scrcpy）。

补齐旧 ``config_walker.py`` 的最大盲区：之前直拉 ``scrcpy.exe`` 绕过了控制器，
导致「退出码 2 被误写成进程崩溃」「点停止被误报崩溃」这类 GUI 呈现层 bug 不在测试路径上。

本文件用**真实** ``launch_qprocess``（真拉起 scrcpy），但仍断言 GUI 呈现层：
- 失败时：顶部红条标题/详情、StatusBanner 可见性、运行态回安全态、按钮/设备栏可用性、
  日志面板 SCRCPY ERROR 原文、会话落盘退出原因。
- 成功时：进入运行态、无红条、点停止后运行态回安全态且无崩溃红条。

标记 ``@pytest.mark.real_device``：无设备时自动 skip（由 tests/conftest 的 ``device`` 夹具兜底）。
安全约定：成功用例用 ``--no-window`` 避免创建 SDL 窗口（headless 友好），且短跑即停；
不测 ``turnOff`` / ``powerOff`` 等副作用项。

注意：本文件与 ``tests/test_gui_config_matrix_offline.py``（L1）断言逻辑一致，
只把「进程来源」由 FakeProc 换成真实 scrcpy；共享断言保证两套结果等价。
"""
import time

import pytest
from PyQt6.QtTest import QSignalSpy

from app.controller import AppController
from ui.main_window import MainWindow
from tests.gui_helpers import patch_logs_dir

pytestmark = [pytest.mark.real_device, pytest.mark.gui]


def _assert_session_log(tmp_path, expected_substr):
    logs = list(tmp_path.glob("session_*.log"))
    assert logs, "未生成会话日志文件"
    text = logs[-1].read_text(encoding="utf-8")
    assert expected_substr in text, f"会话日志缺少 {expected_substr!r}：\n{text}"


def _build(tmp_path, serial):
    patch_logs_dir(tmp_path)
    ctrl = AppController()
    mw = MainWindow(ctrl)
    mw.show()
    ctrl.set_value("device", serial)
    return mw, ctrl


# ============================ L2·F1：真实设备不支持 AV1（退出码 2） ============================
def test_L2_F1_av1_real_device(qt_core_app, tmp_path, device):
    """真实复现用户踩到的场景：选 AV1 → scrcpy 退出码 2。

    GUI 必须显示「启动失败：设备不支持所选编码或配置」+ scrcpy 报错原文，
    **不再**出现「进程崩溃（被系统/连接层杀死）」误报。
    """
    mw, ctrl = _build(tmp_path, device)
    try:
        ctrl.set_value("vcodec", "av1")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)
        ctrl.launch()
        assert len(run_spy) >= 1 and run_spy[0][0] == True  # 进入运行态
        assert err_spy.wait(20000)  # 等真实 scrcpy 退出（AV1 失败较快）
        # 红条 + 文案（关键修复点：标题是「启动失败」而非「进程崩溃」）
        assert mw.status_banner.isVisible()
        assert mw.status_banner._title.text() == "启动失败"
        # 详情不含「被系统/连接层杀死」误报
        assert "被系统/连接层杀死" not in mw.status_banner._detail.text()
        # 信号层
        assert err_spy[0][0] == "启动失败"
        assert "被系统/连接层杀死" not in err_spy[0][1]
        # 设备不支持 AV1 的报错原文被 GUI 捕获（面板日志）
        panel_text = "\n".join(log_lines)
        assert "Could not create default video encoder for av1" in panel_text
        # 运行态回安全态 + 控件恢复
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False
        # 会话落盘退出原因
        _assert_session_log(tmp_path, "退出 码=2")
        _assert_session_log(tmp_path, "运行错误：设备不支持所选编码或配置")
    finally:
        ctrl.stop()
        ctrl.shutdown()


# ============================ L2·成功：默认配置（--no-window）真实投屏 ============================
def test_L2_success_default_real_device(qt_core_app, tmp_path, device):
    """真实启动 scrcpy（无窗口，短跑即停）：进入运行态 → 无红条 → 停止后回安全态且无误报。"""
    mw, ctrl = _build(tmp_path, device)
    ctrl.set_value("noWindow", True)  # headless 友好：不创建 SDL 窗口
    try:
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)
        ctrl.launch()
        # 进入运行态
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        assert mw.stop_btn.isEnabled() is True
        assert mw.launch_btn.isEnabled() is False
        assert mw.device_bar.auto_btn.isEnabled() is False
        # 真实运行 ~2s
        qt_core_app.processEvents()
        time.sleep(2)
        # 用户点「停止」
        ctrl.stop()
        # 等 kill→finished 经事件循环传播（scrcpy 需片刻退出，_pump 线程异步发 finished）
        time.sleep(1.5)
        qt_core_app.processEvents()
        qt_core_app.processEvents()
        # 成功 + 主动停止：绝不弹崩溃红条
        assert len(err_spy) == 0, "成功投屏 + 主动停止不应误报崩溃红条"
        assert mw.status_banner.isVisible() is False
        # 运行态回安全态（stop 同步一次 + finished 异步一次）
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False
        # 退出原因进入面板日志（用户主动停止应记录为「用户主动停止」而非
        # 「启动失败 / 进程崩溃」；Windows 上 kill→TerminateProcess 退出码=1，
        # 平台差异不影响此语义断言）。
        panel_text = "\n".join(log_lines)
        assert "用户主动停止" in panel_text, \
            "主动停止应在面板日志标记为用户主动停止（非崩溃 / 启动失败）"
    finally:
        ctrl.stop()
        ctrl.shutdown()
