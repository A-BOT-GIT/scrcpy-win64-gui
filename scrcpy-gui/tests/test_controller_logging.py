"""离线单测：controller 会话级运行日志（更底层断流排查能力）。

不依赖真实设备 / 不真实拉起 scrcpy，专注验证：
- 每条日志带 [时:分:秒.毫秒] + [级别] 前缀；
- 退出码 / 退出状态 → 可读原因映射（按 scrcpy 退出码语义）；
- 非 0 退出时从 scrcpy 日志提炼 ERROR 行，emit errorOccurred 给可读红条；
- 捕获 QProcess.errorOccurred（进程层崩溃/连接错误，原完全缺失）；
- 设备先于 scrcpy 在 adb 层掉线时记 DEVICE 事件，且去抖只记一次。

落盘文件（logs/session_*.log）与 2s 定时器设备轮询依赖真实会话，由
``tests/real_device`` 目录的实机用例在真机连接时覆盖。
"""

import re

import pytest
from PyQt6.QtCore import QProcess

from app.controller import AppController, _exit_reason


def _collect(ctrl):
    lines = []
    ctrl.logLine.connect(lines.append)
    return lines


def test_emit_log_has_timestamp_and_level(qt_core_app):
    """每条日志必须带 [HH:MM:SS.mmm] + [级别] 前缀。"""
    ctrl = AppController()
    try:
        lines = _collect(ctrl)
        ctrl._emit_log("SCRCPY", "Texture: 1440x3120")
        assert len(lines) == 1
        m = re.fullmatch(
            r"\[\d{2}:\d{2}:\d{2}\.\d{3}\] \[SCRCPY\] Texture: 1440x3120",
            lines[0],
        )
        assert m, f"日志格式不符合预期：{lines[0]!r}"
    finally:
        ctrl.shutdown()


def test_exit_reason_mapping(qt_core_app):
    """退出码 + 退出状态 → 中文可读原因（scrcpy 退出码语义）。

    0=正常；1=启动/参数错误；2=设备/运行时错误；其余非 0 且非 CrashExit=未知。
    """
    assert "正常" in _exit_reason(0, "NormalExit")
    assert "正常" in _exit_reason(0, "CrashExit")  # 码 0 永远正常，不被误报崩溃
    # subprocess 包装把非 0 主动退出判为 CrashExit，按码细分原因
    assert "启动失败" in _exit_reason(1, "CrashExit")
    assert "运行错误" in _exit_reason(2, "CrashExit")
    # 真正异常终止（非 scrcpy 主动退出码）才报「被异常终止」
    assert "被异常终止" in _exit_reason(9, "CrashExit")
    assert "未知退出码" in _exit_reason(3, "NormalExit")


def test_finished_emits_readable_error(qt_core_app):
    """非 0 退出：从 scrcpy 日志提炼 ERROR 行，emit errorOccurred 给可读红条，
    而非笼统「进程崩溃」。复现 AV1 设备不支持场景（退出码 2）。
    """
    ctrl = AppController()
    try:
        errs = []
        ctrl.errorOccurred.connect(lambda t, d: errs.append((t, d)))
        ctrl._proc = None  # 跳过缓冲抓取，直接用预填日志
        ctrl._scrcpy_log = [
            "scrcpy 4.0",
            "[server] ERROR: Could not create default video encoder for av1",
            "List of video encoders:",
            "ERROR: Demuxer 'video': stream disabled due to connection error",
        ]
        ctrl._on_proc_finished(2, QProcess.ExitStatus.CrashExit)
        assert errs, "非 0 退出应触发 errorOccurred"
        title, detail = errs[0]
        assert title == "启动失败", f"标题应为启动失败，实际：{title}"
        assert "Could not create default video encoder for av1" in detail, (
            f"详情应含 scrcpy 报错原文，实际：{detail}"
        )
    finally:
        ctrl.shutdown()


def test_finished_normal_no_error(qt_core_app):
    """正常退出（码 0）不应触发 errorOccurred 红条。"""
    ctrl = AppController()
    try:
        errs = []
        ctrl.errorOccurred.connect(lambda t, d: errs.append((t, d)))
        ctrl._proc = None
        ctrl._scrcpy_log = ["INFO: Renderer: direct3d11"]
        ctrl._on_proc_finished(0, QProcess.ExitStatus.NormalExit)
        assert not errs, "正常退出不应触发 errorOccurred"
    finally:
        ctrl.shutdown()


def test_proc_error_logged(qt_core_app):
    """QProcess.errorOccurred 必须被捕获并记 PROC-ERR 级日志（原缺失）。"""
    ctrl = AppController()
    try:
        lines = _collect(ctrl)
        ctrl._on_proc_error(QProcess.ProcessError.Crashed)
        assert any("PROC-ERR" in ln for ln in lines), "进程错误未被记录"
    finally:
        ctrl.shutdown()


def test_device_offline_logged_once_debounced(qt_core_app):
    """设备先于 scrcpy 在 adb 层掉线：记一次 DEVICE 事件，去抖不刷屏。"""
    ctrl = AppController()
    try:
        lines = _collect(ctrl)
        ctrl._proc = object()  # 占位，模拟会话进行中（非 None 即可）
        ctrl._device_was_online = True
        # 连续两次 offline：只记一次
        ctrl._on_device_online_checked(False)
        ctrl._on_device_online_checked(False)
        dev = [ln for ln in lines if "DEVICE" in ln]
        assert len(dev) == 1, f"掉线事件应只记一次，实际：{dev}"
        # 恢复在线后再次掉线：应再记一次
        ctrl._on_device_online_checked(True)
        ctrl._on_device_online_checked(False)
        dev2 = [ln for ln in lines if "DEVICE" in ln]
        assert len(dev2) == 2, f"恢复后再次掉线应再记一次，实际：{dev2}"
    finally:
        ctrl._proc = None
        ctrl.shutdown()


def test_no_device_event_when_session_stopped(qt_core_app):
    """会话已结束时，设备在线检查结果不应再记日志。"""
    ctrl = AppController()
    try:
        lines = _collect(ctrl)
        ctrl._proc = None  # 会话已结束
        ctrl._on_device_online_checked(False)
        assert not any("DEVICE" in ln for ln in lines), "会话结束后不应记 DEVICE 事件"
    finally:
        ctrl.shutdown()


def test_finished_drains_buffered_output(qt_core_app):
    """scrcpy 块缓冲：运行期不 flush，干净退出（断流即此情形）时才刷出，
    _on_proc_finished 必须在 _proc 置 None 前把这段缓冲抓出来（含断流 WARN）。
    """
    ctrl = AppController()
    try:
        lines = _collect(ctrl)
        ctrl._log_fp = None  # 只验面板信号，不落盘

        class _FakeProc:  # noqa: N801 - 模拟 QProcess
            def readAllStandardOutput(self):
                return b"INFO: Renderer: direct3d11\nWARN: Device disconnected\n"

        ctrl._proc = _FakeProc()
        ctrl._on_proc_finished(0, QProcess.ExitStatus.NormalExit)
        scr = [ln for ln in lines if "SCRCPY" in ln]
        assert scr, "退出时刷出的块缓冲未被抓取"
        assert any(
            "Device disconnected" in ln for ln in scr
        ), "断流 WARN 未被捕获（诊断断流的关键证据丢失）"
        assert any(
            "SESSION" in ln and "正常退出" in ln for ln in lines
        ), "退出原因（正常退出/设备断开）未记录"
        assert ctrl._proc is None, "finished 后应置空 _proc"
    finally:
        ctrl._proc = None
        ctrl.shutdown()
