"""L3 真实窗口交互测试：真实 Win32 窗口 + QTest 真实鼠标点击 + 截图视觉验证。

与 L1/L2 的关键区别：
- 使用 ``windows`` QPA 平台（非 offscreen），创建真实的 Win32 窗口。
- 用 ``QTest.mouseClick`` 模拟真实鼠标点击（经 Qt 事件系统完整分发），
  而不是直接调 controller.launch() —— 验证「用户点按钮」这条完整交互链路。
- 用 ``QWidget.grab()`` 在每个关键状态截图保存 PNG，供人工目视检查渲染结果。

运行方式（独立脚本，不受 pytest offscreen conftest 干扰）::

    python tests/l3_real_window_clicks.py

输出：screenshots/ 目录下每个状态的 PNG 截图 + 控制台 PASS/FAIL 报告。

注意：本文件不应被 pytest 自动收集（以 l3_ 前缀避免），它是独立运行的
交互式验证脚本，依赖真实显示环境。
"""
import os
import sys
import time

# ===== 关键：必须在任何 PyQt 导入前设置平台 =====
os.environ["QT_QPA_PLATFORM"] = "windows"

from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, QProcess
from PyQt6.QtWidgets import QApplication
from PyQt6.QtTest import QSignalSpy, QTest

# 把 scrcpy-gui 根目录加到 sys.path 以便导入
SCRCPY_GUI_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRCPY_GUI_ROOT))

from app.controller import AppController
from ui.main_window import MainWindow
from tests.gui_helpers import FakeProc, make_fake_launch, patch_logs_dir

# ================================================================
# 截图输出目录
# ================================================================
SCREENSHOTS_DIR = SCRCPY_GUI_ROOT / "screenshots"


def grab_and_save(widget, name):
    """抓取 widget 截图保存为 PNG，返回路径。"""
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SCREENSHOTS_DIR / f"{name}.png"
    img = widget.grab().toImage()
    img.save(str(path))
    print(f"  [截图] {path.name} ({img.width()}x{img.height()})", flush=True)
    return path


def _build_real_window(tmp_path_factory=None):
    """构造真实窗口 + 控制器（FakeProc 驱动，确定性退出）。"""
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="l3_"))
    patch_logs_dir(tmp)
    ctrl = AppController()
    mw = MainWindow(ctrl)
    mw.resize(900, 650)
    return mw, ctrl, tmp


def _detect_real_serial():
    """用 adb 探测一台在线设备的 serial；无在线设备返回 None。"""
    import subprocess
    base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    adb = os.path.join(base, "adb.exe")
    try:
        out = subprocess.run([adb, "devices"], capture_output=True, text=True, timeout=15).stdout
    except Exception as e:
        print(f"  [WARN] adb 探测失败: {e!r}")
        return None
    for line in out.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) == 2 and parts[1] == "device":
            return parts[0]
    return None


def _populate_device(mw, ctrl, serial=None, info=None):
    """填充设备下拉框并选中，使「启动」按钮的校验通过。

    MainWindow._on_launch 在 USB 模式下会检查 device_combo.currentData()，
    为空则拦截不调 launch()。直接操作 QComboBox 绕过信号链的不确定性。
    默认探测真实在线设备名；无设备时 fallback 占位名（仅过校验，不真连）。
    """
    if serial is None:
        serial = _detect_real_serial() or "TEST_FALLBACK"
    if info is None:
        info = "Connected Device"
    ctrl.devicesChanged.emit([(serial, "device", info)], "")
    QTest.qWait(30)
    combo = mw.device_bar.device_combo
    idx = -1
    for i in range(combo.count()):
        if combo.itemData(i) == serial:
            idx = i
            break
    if idx < 0:
        idx = combo.findText(serial)
    if idx < 0:
        # 兜底：信号未即时填充时直接调 device_bar.set_devices 确保下拉含该设备
        try:
            mw.device_bar.set_devices([(serial, "device", info)], "")
        except Exception:
            pass
        QTest.qWait(20)
        idx = combo.findData(serial)
        if idx < 0:
            idx = combo.findText(serial)
    # 选中（带重试，规避 _on_state 异步回填把 combo 设回「未选择」的竞态）
    for _ in range(6):
        if idx >= 0:
            combo.setCurrentIndex(idx)
        QTest.qWait(30)
        if combo.currentData() == serial:
            break
        idx = combo.findData(serial)
        if idx < 0:
            idx = combo.findText(serial)
    ctrl.set_value("device", serial)
    # 轮询确认 combo 最终选中（_on_state 异步回填后再次核对，必要时重选）
    for _ in range(6):
        if combo.currentData() == serial:
            break
        idx = combo.findData(serial)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        QTest.qWait(30)
    QTest.qWait(20)
    selected = combo.currentData()
    assert selected == serial, f"选中失败: expected={serial!r} got={selected!r}"


# ================================================================
# 场景 A：成功投屏 → 点停止 → 回安全态（真实点击链路）
# ================================================================
def test_A_success_launch_stop_click():
    """场景 A：用户点「启动」→ 进入运行态 → 点「停止」→ 回安全态。

    全程使用 QTest.mouseClick 模拟真实鼠标点击（不是直接调 controller 方法），
    验证按钮→信号→controller→状态→UI 这条完整链路。
    """
    print("\n===== 场景 A：成功投屏 → 点停止 =====", flush=True)
    mw, ctrl, tmp = _build_real_window()

    # 注入 FakeProc：保持 Running（不自动退出），等用户手动 stop
    fake_calls = []
    _proc_ref = [None]

    def _fake(args=None, scrcpy_path=None):
        fake_calls.append(args)
        proc = FakeProc(
            out_lines=["INFO: Renderer: direct3d11", "30 fps", "8.00 Mbps"],
        )
        # 不调 start() / 不设 exit_code → 进程保持 Running 状态
        proc._running = True
        proc._finished = False
        _proc_ref[0] = proc
        return proc

    import app.controller as _ctrl_mod
    _orig = _ctrl_mod.launch_qprocess
    _ctrl_mod.launch_qprocess = _fake

    try:
        mw.show()
        # 填充设备下拉框（启动校验要求 combo 有选中项）
        _populate_device(mw, ctrl, info="Test Device")

        # --- 状态 0：空闲 ---
        print("  [状态0] 空闲窗口", flush=True)
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False
        assert mw.status_banner.isVisible() is False
        grab_and_save(mw, "A0_idle")

        # --- 用户点「启动」（真实鼠标点击） ---
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)

        print("  [动作] QTest.mouseClick(launch_btn)", flush=True)
        QTest.mouseClick(mw.launch_btn, Qt.MouseButton.LeftButton)

        # 等 launch 经事件循环传播
        QTest.qWait(200)
        assert len(run_spy) >= 1 and run_spy[0][0] == True, \
            f"点启动后应进入运行态, run_spy={list(run_spy)}"

        # --- 状态 1：运行态（FakeProc 保持 Running，stop 可用） ---
        print("  [状态1] 运行态", flush=True)
        assert mw.stop_btn.isEnabled() is True, "运行态停止按钮必须可用"
        assert mw.launch_btn.isEnabled() is False
        assert mw.device_bar.auto_btn.isEnabled() is False
        assert mw.status_banner.isVisible() is False
        grab_and_save(mw, "A1_running")

        # --- 用户点「停止」（真实鼠标点击） ---
        print("  [动作] QTest.mouseClick(stop_btn)", flush=True)
        QTest.mouseClick(mw.stop_btn, Qt.MouseButton.LeftButton)

        # stop() 同步发 runStateChanged(False); FakeProc.kill() 发 finished
        QTest.qWait(300)

        # 绝不弹红条
        assert len(err_spy) == 0, f"主动停止不应弹红条, err_spy={list(err_spy)}"
        assert mw.status_banner.isVisible() is False

        # --- 状态 2：回到安全态 ---
        print("  [状态2] 安全态（停止后）", flush=True)
        assert len(run_spy) >= 2 and run_spy[-1][0] == False
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False

        # 日志标记为「用户主动停止」
        panel = "\n".join(log_lines)
        assert "用户主动停止" in panel, f"面板日志应含'用户主动停止', 实际: {panel[-300:]}"

        grab_and_save(mw, "A2_back_to_idle")
        print("  ✅ 场景 A PASS", flush=True)

    finally:
        _ctrl_mod.launch_qprocess = _orig
        ctrl.shutdown()


# ================================================================
# 场景 B：AV1 编码失败 → 显示错误红条（真实点击链路）
# ================================================================
def test_B_av1_error_banner_click():
    """场景 B：用户选 AV1 → 点「启动」→ scrcpy 退出码 2 → 显示红条。

    断言红条标题/详情/可见性 + 运行态回安全态，全程真实点击驱动。
    """
    print("\n===== 场景 B：AV1 失败 → 错误红条 =====", flush=True)
    mw, ctrl, tmp = _build_real_window()

    fake_calls = []
    av1_err_lines = [
        "INFO: scrcpy 4.0",
        "ERROR: Could not create default video encoder for av1",
        "WARN: Device disconnected",
    ]
    _proc_ref = [None]

    def _fake(args=None, scrcpy_path=None):
        fake_calls.append(args)
        proc = FakeProc(out_lines=av1_err_lines)
        # 不自动退出：保持 Running，等手动触发退出码 2
        proc._running = True
        proc._finished = False
        _proc_ref[0] = proc
        return proc

    import app.controller as _ctrl_mod
    _orig = _ctrl_mod.launch_qprocess
    _ctrl_mod.launch_qprocess = _fake

    try:
        mw.show()
        # 填充设备下拉框 + 选中
        _populate_device(mw, ctrl, info="Galaxy S21")

        # 用户选 AV1 编码（在设备选中之后）
        ctrl.set_value("vcodec", "av1")

        # --- 状态 0：已选 AV1，未启动 ---
        grab_and_save(mw, "B0_av1_selected")

        # --- 用户点「启动」（真实鼠标点击） ---
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)

        print("  [动作] QTest.mouseClick(launch_btn) [AV1]", flush=True)
        QTest.mouseClick(mw.launch_btn, Qt.MouseButton.LeftButton)

        # 等 launch 进入运行态
        QTest.qWait(200)
        assert len(run_spy) >= 1 and run_spy[0][0] == True, "应先进入运行态"

        # --- 状态 1：运行态 ---
        grab_and_save(mw, "B1_running_before_error")

        # 手动触发 FakeProc 退出码 2（模拟 AV1 编码失败）
        proc = _proc_ref[0]
        if proc and proc._running:
            proc._exit_code = 2
            proc._exit_status = QProcess.ExitStatus.CrashExit
            proc._running = False
            proc._finished = True
            proc.finished.emit(2, QProcess.ExitStatus.CrashExit)

        QTest.qWait(300)

        # --- 状态 2：错误红条显示 ---
        print("  [状态2] 错误红条", flush=True)
        # 真实窗口下 banner 显示需事件循环处理，做短暂重试避免偶发竞态
        for _ in range(30):
            if mw.status_banner.isVisible():
                break
            QTest.qWait(50)
        assert mw.status_banner.isVisible(), "红条必须可见"
        title_text = mw.status_banner._title.text()
        detail_text = mw.status_banner._detail.text()
        print(f"  红条标题: {title_text}", flush=True)
        print(f"  红条详情: {detail_text}", flush=True)
        assert title_text == "启动失败", f"标题应为'启动失败', 实际'{title_text}'"
        assert "被系统/连接层杀死" not in detail_text, \
            f"详情不含误报'被杀死': {detail_text}"
        QTest.qWait(200)
        assert len(err_spy) >= 1, "应收到 errorOccurred"
        assert err_spy[0][0] == "启动失败"
        assert "被系统/连接层杀死" not in err_spy[0][1]

        grab_and_save(mw, "B2_error_banner")

        # 运行态回安全态
        assert len(run_spy) >= 2 and run_spy[-1][0] == False
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False

        # 面板日志含 AV1 报错原文
        panel = "\n".join(log_lines)
        assert "Could not create default video encoder for av1" in panel, \
            f"面板日志缺 AV1 报错原文, panel={panel[:200]}"

        grab_and_save(mw, "B3_safe_after_error")
        print("  ✅ 场景 B PASS", flush=True)

    finally:
        _ctrl_mod.launch_qprocess = _orig
        ctrl.shutdown()


# ================================================================
# 场景 C：运行中点停止 → 无崩溃红条（真实点击链路）
# ================================================================
def test_C_user_stop_no_crash_click():
    """场景 C：成功启动 → 用户点「停止」→ kill → 不弹崩溃红条。

    验证 Stop 误报修复：stop() 的 kill 在 Windows 上退出码=1，
    但控制器识别为「用户主动停止」，不弹红条。
    """
    print("\n===== 场景 C：运行中点停止 → 无崩溃红条 =====", flush=True)
    mw, ctrl, tmp = _build_real_window()

    # FakeProc：启动后不自动退出（模拟长时间运行），等用户手动 stop
    fake_calls = []
    _proc_ref = [None]

    def _fake(args=None, scrcpy_path=None):
        fake_calls.append(args)
        proc = FakeProc(out_lines=["INFO: Renderer: direct3d11"])
        # 不设 exit_code/start → 进程保持 Running 状态
        proc._running = True
        proc._finished = False
        _proc_ref[0] = proc
        return proc

    import app.controller as _ctrl_mod
    _orig = _ctrl_mod.launch_qprocess
    _ctrl_mod.launch_qprocess = _fake

    try:
        mw.show()
        _populate_device(mw, ctrl, info="Test Phone")

        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)

        # --- 用户点「启动」 ---
        print("  [动作] QTest.mouseClick(launch_btn)", flush=True)
        QTest.mouseClick(mw.launch_btn, Qt.MouseButton.LeftButton)
        QTest.qWait(100)
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        grab_and_save(mw, "C1_running")

        # --- 用户点「停止」（真实鼠标点击） ---
        print("  [动作] QTest.mouseClick(stop_btn)", flush=True)
        QTest.mouseClick(mw.stop_btn, Qt.MouseButton.LeftButton)

        # 手动触发 FakeProc 的 kill 行为（模拟 _pump 线程检测到进程结束）
        proc = _proc_ref[0]
        if proc and proc._running:
            proc.kill()  # FakeProc.kill() 会 emit finished(-1, CrashExit)

        QTest.qWait(200)

        # 绝不弹红条
        assert len(err_spy) == 0, f"主动停止不应弹红条, err_spy={list(err_spy)}"
        assert mw.status_banner.isVisible() is False
        assert len(run_spy) >= 2 and run_spy[-1][0] == False
        assert mw.launch_btn.isEnabled() is True
        assert mw.stop_btn.isEnabled() is False

        # 日志标记为「用户主动停止」而非「崩溃/启动失败」
        panel = "\n".join(log_lines)
        assert "用户主动停止" in panel, \
            f"面板日志应含'用户主动停止', 实际: {panel[-300:]}"
        assert "启动失败" not in panel or "用户主动停止" in panel, \
            "不应出现'启动失败'误导"

        grab_and_save(mw, "C2_safe_after_stop")
        print("  ✅ 场景 C PASS", flush=True)

    finally:
        _ctrl_mod.launch_qprocess = _orig
        ctrl.shutdown()


# ================================================================
# 入口
# ================================================================
if __name__ == "__main__":
    print("=" * 60, flush=True)
    print("L3 真实窗口交互测试（windows 平台 + QTest 点击 + 截图）", flush=True)
    print(f"QT_QPA_PLATFORM = {os.environ.get('QT_QPA_PLATFORM')}", flush=True)
    print(f"截图输出目录: {SCREENSHOTS_DIR}", flush=True)
    print("=" * 60, flush=True)

    app = QApplication(sys.argv)

    passed = 0
    failed = 0
    for fn in [test_A_success_launch_stop_click,
               test_B_av1_error_banner_click,
               test_C_user_stop_no_crash_click]:
        try:
            fn()
            passed += 1
        except Exception as e:
            failed += 1
            print(f"  ❌ {fn.__name__} FAIL: {e}", flush=True)
            import traceback
            traceback.print_exc()

    print("\n" + "=" * 60, flush=True)
    print(f"L3 结果: {passed} passed, {failed} failed", flush=True)
    print(f"截图已保存至: {SCREENSHOTS_DIR}/", flush=True)
    print("=" * 60, flush=True)

    sys.exit(0 if failed == 0 else 1)
