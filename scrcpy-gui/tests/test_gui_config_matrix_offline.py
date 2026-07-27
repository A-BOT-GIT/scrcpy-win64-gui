"""L1 离线 GUI 集成套件（经 AppController.launch() 完整链路，FakeProc 驱动）。

补齐旧 ``config_walker.py`` 的盲区：所有组合都**经控制器**触发，且失败场景
**断言 GUI 呈现层**（顶部红条 / 运行态 / 按钮 / 设备栏 / 日志面板 / 会话落盘），
而不是只看 scrcpy 进程退出码。

覆盖：
- F1–F8 失败 / 拦截场景（带 MainWindow，断言呈现层）
- 全 STATE_KEYS 成功取值遍历（经 controller.launch 完整链路，断言无红条 + 运行态回安全态）
- 一个完整 GUI 成功用例（经 MainWindow 断言按钮/设备栏切换）

不依赖真实设备、不真拉起 scrcpy（FakeProc 模拟），作为 CI 门禁。
"""
import pytest
from PyQt6.QtCore import QProcess
from PyQt6.QtTest import QSignalSpy

from app.controller import AppController
from app.signals import STATE_KEYS, default_state
from ui.main_window import MainWindow
from tests.gui_helpers import make_fake_launch, patch_logs_dir


# 每个 state 键的代表性「成功取值」（GUI 层只验证 launch 链路，不真拉 scrcpy，
# 故取值只需合法、不触发设备相关失败）。
SUCCESS_VALUES = {
    "device": "SERIAL",
    "connMode": "usb",
    "tcpip": True,
    "ip": "192.168.1.10",
    "port": "5555",
    "displayId": "0",
    "wifiOpt": True,
    "vcodec": "h264",
    "maxSize": "1024",
    "bitrate": "8",
    "maxFps": "60",
    "crop": "0:0:100:100",
    "capOri": "port",
    "noVideo": True,
    "audio": False,
    "noAudioPlay": True,
    "acodec": "aac",
    "abitrate": "128",
    "abuffer": "50",
    "control": False,
    "otg": True,
    "keyboard": "uhid",
    "mouse": "uhid",
    "gamepad": True,
    "showTouches": True,
    "turnOff": True,
    "stayAwake": True,
    "powerOff": True,
    "record": True,
    "recPath": "record.mp4",
    "recFmt": "mp4",
    "fullscreen": True,
    "ontop": True,
    "borderless": True,
    "noWindow": True,
    "winTitle": "t",
    "renderFit": "cover",
    "noSaver": True,
    "winX": 10,
    "winY": 20,
    "winW": 300,
    "winH": 400,
    "preset_name": "x",
    "expertMode": True,
}


def _build_app(monkeypatch, tmp_path, **fake_kwargs):
    """构造 MainWindow + AppController，会话日志重定向到 tmp，launch_qprocess 替身为 FakeProc。"""
    patch_logs_dir(tmp_path)
    ctrl = AppController()
    mw = MainWindow(ctrl)
    mw.show()  # offscreen 下使祖先可见，status_banner.isVisible() 才能反映 show_error 结果
    monkeypatch.setattr("app.controller.launch_qprocess", make_fake_launch(**fake_kwargs))
    return mw, ctrl


def _assert_session_log(tmp_path, expected_substr):
    logs = list(tmp_path.glob("session_*.log"))
    assert logs, "未生成会话日志文件"
    text = logs[-1].read_text(encoding="utf-8")
    assert expected_substr in text, f"会话日志缺少 {expected_substr!r}：\n{text}"


# ============================ F1：设备不支持 AV1 ============================
def test_F1_av1_unsupported_error_banner(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=[
            "scrcpy 4.0",
            "[server] ERROR: Could not create default video encoder for av1",
            "List of video encoders:",
            "ERROR: Demuxer 'video': stream disabled due to connection error",
        ],
        exit_code=2,
    )
    try:
        ctrl.set_value("device", "R5CN30JRJYL")
        ctrl.set_value("vcodec", "av1")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)

        ctrl.launch()
        assert len(run_spy) >= 1 and run_spy[0][0] == True  # 进入运行态
        assert err_spy.wait(2000)  # 等 errorOccurred

        # 红条 + 文案（关键修复点：标题「启动失败」而非「进程崩溃」）
        assert mw.status_banner.isVisible()
        assert mw.status_banner._title.text() == "启动失败"
        assert "被系统/连接层杀死" not in mw.status_banner._detail.text()
        # 信号层
        assert err_spy[0][0] == "启动失败"
        assert "被系统/连接层杀死" not in err_spy[0][1]
        # 设备不支持 AV1 的报错原文被 GUI 捕获（面板日志）
        assert "Could not create default video encoder for av1" in "\n".join(log_lines)
        # 运行态回安全态
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        # 按钮 / 设备栏恢复可用
        assert mw.stop_btn.isEnabled() is False
        assert mw.launch_btn.isEnabled() is True
        assert mw.device_bar.auto_btn.isEnabled() is True
        assert mw.device_bar.connect_btn.isEnabled() is True
        # 日志面板含 SCRCPY ERROR 原文
        assert any("ERROR" in ln and "SCRCPY" in ln for ln in log_lines)
        # 会话落盘含退出原因（不再误报「进程崩溃」）
        _assert_session_log(tmp_path, "退出 码=2")
        _assert_session_log(tmp_path, "运行错误：设备不支持所选编码或配置")
    finally:
        ctrl.shutdown()


# ============================ F2：设备不支持 HEVC ============================
def test_F2_hevc_unsupported_error_banner(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=[
            "scrcpy 4.0",
            "[server] ERROR: Could not create default video encoder for hevc",
            "ERROR: Demuxer 'video': stream disabled due to connection error",
        ],
        exit_code=2,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        ctrl.set_value("vcodec", "h265")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        ctrl.launch()
        assert err_spy.wait(2000)
        assert err_spy[0][0] == "启动失败"
        assert "Could not create default video encoder for hevc" in err_spy[0][1]
        assert mw.status_banner.isVisible()
        assert mw.status_banner._title.text() == "启动失败"
        assert mw.launch_btn.isEnabled() is True
        _assert_session_log(tmp_path, "退出 码=2")
    finally:
        ctrl.shutdown()


# ============================ F3：无效参数（退出码 1） ============================
def test_F3_invalid_param_error_banner(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["ERROR: Unknown option --video-codec=xxx"],
        exit_code=1,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        ctrl.set_value("vcodec", "xxx")  # 非法编码名
        err_spy = QSignalSpy(ctrl.errorOccurred)
        ctrl.launch()
        assert err_spy.wait(2000)
        assert err_spy[0][0] == "启动失败"
        assert "Unknown option" in err_spy[0][1]
        assert mw.status_banner.isVisible()
        _assert_session_log(tmp_path, "退出 码=1")
        _assert_session_log(tmp_path, "启动失败：参数无效或设备/编码不支持")
    finally:
        ctrl.shutdown()


# ============================ F4：未选设备拦截（不拉起） ============================
def test_F4_no_device_intercept(qt_core_app, monkeypatch, tmp_path):
    patch_logs_dir(tmp_path)
    ctrl = AppController()
    mw = MainWindow(ctrl)
    try:
        calls = []
        monkeypatch.setattr(
            "app.controller.launch_qprocess", make_fake_launch(calls=calls)
        )
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        # 强制设备下拉为「未选择」（data=""），使 usb 模式校验拦截
        mw.device_bar.device_combo.setCurrentIndex(0)
        mw._on_launch()
        # 关键不变量：未拉起 scrcpy、未进入运行态、无崩溃红条
        assert calls == [], "未选设备不应拉起 scrcpy"
        assert len(run_spy) == 0, "拦截场景不应进入运行态"
        assert len(err_spy) == 0, "拦截不应误报崩溃红条"
        assert mw.status_banner.isVisible() is False
        assert "请先选择设备" in mw.statusbar.currentMessage()
    finally:
        ctrl.shutdown()


# ============================ F5：进程级错误（errorOccurred 信号） ============================
def test_F5_process_error_logged_no_false_crash(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path, proc_error=QProcess.ProcessError.Crashed
    )
    try:
        err_spy = QSignalSpy(ctrl.errorOccurred)  # 控制器对外红条信号
        log_lines = []
        ctrl.logLine.connect(log_lines.append)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.launch()
        # 进程错误走 _on_proc_error（仅记 PROC-ERR 日志），不触发控制器 errorOccurred 红条
        assert err_spy.wait(1000) is False
        assert mw.status_banner.isVisible() is False
        assert any("PROC-ERR" in ln for ln in log_lines), "进程错误未记 PROC-ERR 日志"
        # 绝不把进程错误误报成「被系统/连接层杀死」崩溃
        assert not any("被系统/连接层杀死" in ln for ln in log_lines)
        # 至少进入了运行态（launch 同步发 True），但 finished 未触发故无 False
        assert len(run_spy) >= 1 and run_spy[0][0] == True
    finally:
        ctrl.shutdown()


# ============================ F6：未知退出码（码 9） ============================
def test_F6_unknown_exit_code_error_banner(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["fatal: unexpected internal failure"],
        exit_code=9,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        ctrl.launch()
        assert err_spy.wait(2000)
        assert err_spy[0][0] == "scrcpy 异常退出"
        assert "被异常终止" in err_spy[0][1]
        assert mw.status_banner.isVisible()
        assert mw.launch_btn.isEnabled() is True
        _assert_session_log(tmp_path, "退出 码=9")
    finally:
        ctrl.shutdown()


# ============================ F7：运行中断开（退出码 0，无红条） ============================
def test_F7_runtime_disconnect_no_banner(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["INFO: Renderer: direct3d11", "WARN: Device disconnected"],
        exit_code=0,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)
        ctrl.launch()
        assert err_spy.wait(1000) is False  # 退出码 0 → 无红条
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.status_banner.isVisible() is False
        assert any("Device disconnected" in ln for ln in log_lines)
        _assert_session_log(tmp_path, "正常退出（设备断开")
    finally:
        ctrl.shutdown()


# ============================ F8：launch_qprocess 返回 None ============================
def test_F8_launch_returns_none(qt_core_app, monkeypatch, tmp_path):
    patch_logs_dir(tmp_path)
    ctrl = AppController()
    mw = MainWindow(ctrl)
    mw.show()  # 同 _build_app：使 banner.isVisible() 能反映 show_error
    try:
        monkeypatch.setattr(
            "app.controller.launch_qprocess",
            lambda args=None, scrcpy_path=None: None,
        )
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.launch()
        # 守卫：同步发射「启动失败：无法拉起 scrcpy 进程」+ 运行态回安全态
        assert len(err_spy) >= 1
        assert err_spy[0][0] == "启动失败"
        assert "无法拉起 scrcpy 进程" in err_spy[0][1]
        assert mw.status_banner.isVisible()
        assert mw.status_banner._title.text() == "启动失败"
        assert len(run_spy) >= 1 and run_spy[0][0] == False
        assert mw.launch_btn.isEnabled() is True
    finally:
        ctrl.shutdown()


# ============================ 成功：完整 GUI 链路（经 MainWindow） ============================
def test_success_full_gui(qt_core_app, monkeypatch, tmp_path):
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["INFO: Renderer: direct3d11"],
        exit_code=0,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.launch()
        # 运行态：停止可用、启动禁用、一键投屏禁用
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        assert mw.stop_btn.isEnabled() is True
        assert mw.launch_btn.isEnabled() is False
        assert mw.device_bar.auto_btn.isEnabled() is False
        # 退出码 0 → 无红条
        assert err_spy.wait(1000) is False
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.status_banner.isVisible() is False
        # 停止后恢复
        assert mw.stop_btn.isEnabled() is False
        assert mw.launch_btn.isEnabled() is True
        assert mw.device_bar.auto_btn.isEnabled() is True
        _assert_session_log(tmp_path, "退出 码=0")
    finally:
        ctrl.shutdown()


# ============================ F9：用户主动停止不应误报崩溃红条 ============================
def test_F9_user_stop_no_error_banner(qt_core_app, monkeypatch, tmp_path):
    """点「停止」→ kill → scrcpy 退出码 -1；控制器应识别为正常关闭，不弹红条。

    这是 GUI 测试纪律抓到的真实 bug：stop() 之前未标记用户停止，
    _on_proc_finished 会把 kill 退出码 -1 误报为「scrcpy 异常退出」崩溃红条。
    """
    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["INFO: Renderer: direct3d11"],
        exit_code=0,
    )
    try:
        ctrl.set_value("device", "SERIAL")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.launch()
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        # 用户点「停止」
        ctrl.stop()
        # 等 finished(-1) 经事件循环触发
        qt_core_app.processEvents()
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, lambda: None)
        qt_core_app.processEvents()
        # 不应弹红条；运行态回安全态
        assert len(err_spy) == 0, "用户主动停止不应误报崩溃红条"
        assert mw.status_banner.isVisible() is False
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.launch_btn.isEnabled() is True
    finally:
        ctrl.shutdown()


# ============================ 成功：全 STATE_KEYS 取值遍历（经 controller.launch） ============================
@pytest.mark.parametrize(
    "key", [k for k in STATE_KEYS if k in SUCCESS_VALUES]
)
def test_success_each_state_key(qt_core_app, monkeypatch, tmp_path, key):
    """每个 state 键的代表性成功取值都至少经过一次 controller.launch() 完整链路。

    断言：进入运行态 → 退出码 0 → 无红条 → 运行态回安全态（不崩溃、不误报）。
    """
    patch_logs_dir(tmp_path)
    ctrl = AppController()
    try:
        monkeypatch.setattr(
            "app.controller.launch_qprocess",
            make_fake_launch(exit_code=0, out_lines=["INFO: Renderer: direct3d11"]),
        )
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.set_value(key, SUCCESS_VALUES[key])
        ctrl.launch()
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        assert err_spy.wait(1000) is False  # 成功：无红条
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
    finally:
        ctrl.shutdown()


# ============================ 预设：加载含跨设备字段 → 经 MainWindow launch() ============================
def test_preset_load_env_keys_then_launch(qt_core_app, monkeypatch, tmp_path):
    """加载含 displayId/recPath 的预设，再经 MainWindow.launch() 完整链路。

    - load_preset 应发软提示（displayId/recPath 跨设备提醒）；
    - 未含字段应回到默认（纯净覆盖，不残留）；
    - launch() 走完整链路进入运行态、退出码 0、无红条（驱动 FakeProc）。
    直接验证预设产物（P0 纯净覆盖 + P1-6 软提示）经 GUI 完整链路可用。
    """
    from core.presets import PresetManager

    mw, ctrl = _build_app(
        monkeypatch, tmp_path,
        out_lines=["INFO: Renderer: direct3d11"],
        exit_code=0,
    )
    try:
        # 预设存储指向临时目录，避免污染 ~/.scrcpy-gui
        ctrl.presets = PresetManager(str(tmp_path))
        # 预设只包含部分键（bitrate + 跨设备字段），且 state 先被手动污染
        ctrl.set_value("vcodec", "h265")           # 会被纯净覆盖重置
        ctrl.presets.save("demo", {"bitrate": "4M", "displayId": "1", "recPath": "/tmp/x.mp4"})

        status_spy = QSignalSpy(ctrl.statusMessage)
        ctrl.load_preset("demo")

        # 软提示：含跨设备字段
        assert len(status_spy) >= 1
        assert "displayId" in status_spy[0][0] and "recPath" in status_spy[0][0]
        # 纯净覆盖：预设包含的键生效，未含键回到默认（vcodec 不再残留 h265）
        assert ctrl.state["bitrate"] == "4M"
        assert ctrl.state["displayId"] == "1"
        assert ctrl.state["recPath"] == "/tmp/x.mp4"
        assert ctrl.state["vcodec"] == ""          # 未含字段回到默认
        assert ctrl.state["preset_name"] == "demo"

        # 经 MainWindow 完整链路 launch：device 已设，走成功路径
        ctrl.set_value("device", "SERIAL")
        err_spy = QSignalSpy(ctrl.errorOccurred)
        run_spy = QSignalSpy(ctrl.runStateChanged)
        ctrl.launch()
        assert len(run_spy) >= 1 and run_spy[0][0] == True
        assert err_spy.wait(1000) is False         # 成功：无红条
        assert len(run_spy) >= 2 and run_spy[len(run_spy) - 1][0] == False
        assert mw.status_banner.isVisible() is False
    finally:
        ctrl.shutdown()
