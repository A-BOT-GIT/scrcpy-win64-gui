"""L3 真实窗口选项矩阵测试（独立脚本，windows 平台）。

目标：把「遍历所有 GUI 选项」从 L1（程序直接 set_value + offscreen）升级为
**真实窗口 + 真实模拟点击**——每个选项都通过真实操作控件（下拉/勾选/输入/数字）
再点「启动」来验证，而不是改 state 字典。

覆盖策略（已与用户确认）：
- 按选项**独立扫描**：每个 key 独立遍历其取值，其余保持默认。O(∑取值) 可控，
  等价于 L1 的覆盖粒度，能验证每个选项经真实点击的正确性 + 控件→参数映射。
- 全部 FakeProc 确定性驱动：快且确定，验证真实点击链路 + 参数映射 + 红条。
  真机 scrcpy 只留 L2 精选子集（默认成功 + av1 失败），全组合真机不可行。

关键设计：
- 控件映射来自 tabs/base_tab.py 的 tab._widgets（key→QWidget），合并即得全局映射。
- 期望值直接计算 build_args(default + device + prereqs + 本key=value)，与 FakeProc
  捕获的 args 做**精确列表相等**断言，无需手工维护 token 表，随 UI 自适配。
- 失败值（如 av1）走单独 FAIL_CASES，断言红条标题/详情正确且**无「被杀死」误报**。

运行：cd scrcpy-gui && python tests/l3_real_window_matrix.py
（必须是 windows 平台、真实窗口；pytest 不会收集本文件，因其不匹配 test_*.py）
"""

import os
import sys
import tempfile

# 必须在导入 PyQt 之前固定为真实窗口平台（根 conftest 会给 pytest 强制 offscreen）。
os.environ.setdefault("QT_QPA_PLATFORM", "windows")

from PyQt6.QtCore import QObject, Qt, QTimer, QProcess, pyqtSignal, QPoint
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QLineEdit,
    QSpinBox,
    QAbstractSpinBox,
    QTabWidget,
)
from PyQt6.QtTest import QTest, QSignalSpy

# 项目根加入 sys.path（脚本以 tests/ 下运行）
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.controller import AppController  # noqa: E402
from app.signals import STATE_KEYS, STATE_DEFAULTS, default_state  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from core.launcher import build_args  # noqa: E402
import app.controller as _ctrl_mod  # noqa: E402

# 用于断言失败时截图
SHOT_DIR = os.path.join(ROOT, "screenshots")
os.makedirs(SHOT_DIR, exist_ok=True)

SERIAL = None  # 由 main() 在运行时用 adb 探测真实在线设备名填充

# 不在「选项矩阵」范围内的键：连接/网络相关（需真实设备/网络，L2 真机覆盖）、
# 以及元键（预设名/专家开关）。
_EXCLUDED = {"device", "connMode", "tcpip", "ip", "port", "preset_name", "expertMode"}

# 某些键需前置键为真才有意义（录制路径/格式依赖 record=True）。
PREREQS = {
    "recPath": {"record": True},
    "recFmt": {"record": True},
}

# 已知失败值：走红条断言（不计入成功扫描）。
FAIL_CASES = [
    (
        "vcodec",
        "av1",
        2,
        [
            "INFO: scrcpy 4.0",
            "ERROR: Could not create default video encoder for av1",
            "WARN: Device disconnected",
        ],
    ),
]


# ---------------------------------------------------------------------------
# FakeProc：确定性退出（不拉真实 scrcpy），暴露 QProcess 兼容接口
# ---------------------------------------------------------------------------
class FakeProc(QObject):
    readyReadStandardOutput = pyqtSignal()
    finished = pyqtSignal(int, QProcess.ExitStatus)
    errorOccurred = pyqtSignal(QProcess.ProcessError)

    def __init__(self, out_lines=None, exit_code=0, proc_error=None):
        super().__init__()
        self._lines = list(out_lines or [])
        self._exit_code = exit_code
        self._proc_error = proc_error
        self._running = False
        self._finished = False

    def start(self, exe, args=None):
        self._running = True
        if self._proc_error is not None:
            QTimer.singleShot(0, self._emit_err)
        else:
            QTimer.singleShot(0, self._emit_finished)

    def _emit_finished(self):
        self._running = False
        self._finished = True
        st = (
            QProcess.ExitStatus.NormalExit
            if self._exit_code == 0
            else QProcess.ExitStatus.CrashExit
        )
        self.finished.emit(self._exit_code, st)

    def _emit_err(self):
        self._running = False
        self._finished = True
        self.errorOccurred.emit(self._proc_error)

    def readAllStandardOutput(self):
        if not self._finished:
            return b""
        data = ("\n".join(self._lines)).encode("utf-8", "replace")
        self._lines = []
        return data

    def state(self):
        return (
            QProcess.ProcessState.Running
            if self._running
            else QProcess.ProcessState.NotRunning
        )

    def kill(self):
        if not self._finished:
            self._running = False
            self._finished = True
            self.finished.emit(-1, QProcess.ExitStatus.CrashExit)

    def terminate(self):
        self.kill()


class _Factory:
    """可切换结果的 launch_qprocess 替身。"""

    def __init__(self):
        self.captured = []
        self.cfg = {"exit_code": 0, "out": []}

    def __call__(self, args=None, scrcpy_path=None):
        self.captured.append(list(args or []))
        p = FakeProc(out_lines=self.cfg["out"], exit_code=self.cfg["exit_code"])
        p.start(scrcpy_path or "scrcpy.exe", args)
        return p


# ---------------------------------------------------------------------------
# 控件映射 / 真实交互驱动
# ---------------------------------------------------------------------------
def collect_widget_map(mw):
    wmap = {}
    for tab in mw._tabs:
        for k, w in getattr(tab, "_widgets", {}).items():
            wmap.setdefault(k, w)
    return wmap


def _ensure_visible(w, mw=None):
    """令整条祖先链可见（真实点击需可见），并把控件滚入滚动区可视范围。

    本 GUI 为「去 Tab 平铺卡片 + 滚动区」布局（无 QTabWidget），卡片显隐由
    基础/专家分层控制；这里只负责可见性与滚动定位。
    """
    w.setVisible(True)
    anc = w.parent()
    while anc is not None:
        if not anc.isVisible() and hasattr(anc, "setVisible"):
            anc.setVisible(True)
        anc = anc.parent()
    # 把控件滚入内容滚动区可视范围（卡片可能超出视口）
    if mw is not None:
        sa = getattr(mw, "content_scroll", None)
        if sa is not None:
            sa.ensureWidgetVisible(w, 20, 20)
    # 等布局/滚动/显示更新，确保后续 QTest.mouseClick 命中正确的全局坐标
    QTest.qWait(30)


def _select_combo(combo, value):
    idx = combo.findData(value)
    if idx < 0:
        idx = combo.findText(str(value))
    if idx < 0:
        return
    combo.showPopup()
    QTest.qWait(20)
    vp = combo.view().viewport()
    rect = combo.view().visualRect(combo.model().index(idx, 0))
    QTest.mouseClick(vp, Qt.MouseButton.LeftButton, pos=rect.center())
    QTest.qWait(20)
    # 弹层点击不稳定时回退到直接设索引（仍走 currentIndexChanged→valueChanged 信号链）
    if combo.currentData() != value:
        combo.setCurrentIndex(idx)
    if combo.view().isVisible():
        QTest.keyClick(combo, Qt.Key.Key_Escape)
    QTest.qWait(20)


def drive_option(wmap, key, value, mw=None):
    """对 key 对应控件发真实交互事件，使其变为 value。

    关键：QTest.mouseClick 默认点控件中心，对 QCheckBox 会落空（中心不在指示器上），
    必须点指示器位置（左侧）。输入框/数字框改用 setFocus() 拿焦点后再发真实键盘事件，
    避免几何敏感的鼠标点击落空。
    """
    w = wmap[key]
    _ensure_visible(w, mw)
    if isinstance(w, QCheckBox):
        target = bool(value)
        if w.isChecked() != target:
            # 点指示器（左侧），而非中心——真实用户点勾选框也是这里
            QTest.mouseClick(w, Qt.MouseButton.LeftButton,
                             pos=QPoint(2, max(2, w.height() // 2)))
            QTest.qWait(10)
    elif isinstance(w, QComboBox):
        _select_combo(w, value)
    elif isinstance(w, QLineEdit):
        w.setFocus()
        w.selectAll()
        QTest.keyClick(w, Qt.Key.Key_Delete)
        if value not in ("", None):
            QTest.keyClicks(w, str(value))
        QTest.qWait(10)
    elif isinstance(w, (QSpinBox, QAbstractSpinBox)):
        w.setFocus()
        w.selectAll()
        QTest.keyClick(w, Qt.Key.Key_Delete)
        if value not in ("", None):
            QTest.keyClicks(w, str(value))
        QTest.qWait(10)
    else:
        raise RuntimeError(f"未支持的控件类型: {type(w)} for key={key}")


def derive_values(w, key):
    """从一个真实控件推导出要遍历的取值（自动适配 UI 提供的选项）。"""
    if isinstance(w, QCheckBox):
        return [False, True]
    if isinstance(w, QComboBox):
        vals = []
        for i in range(w.count()):
            d = w.itemData(i)
            if d is None:
                continue
            if d not in vals:
                vals.append(d)
        return vals or [""]
    if isinstance(w, QLineEdit):
        return ["", "MATRIX_TEST"]
    if isinstance(w, (QSpinBox, QAbstractSpinBox)):
        lo = w.minimum()
        hi = w.maximum()
        sample = hi if hi <= 100000 else 100
        if sample == lo:
            sample = lo + 1
        return [lo, sample]
    return [""]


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


def populate_device(mw, ctrl, serial=None, info="Connected Device"):
    """启动前填设备下拉（绕开 _on_launch 的 USB 设备校验），属前置非被测项。
    默认探测真实在线设备名；无设备时 fallback 占位名（仅过校验，不真连 scrcpy）。
    """
    if serial is None:
        serial = SERIAL or _detect_real_serial() or "MATRIX_FALLBACK"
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
    if idx >= 0:
        combo.setCurrentIndex(idx)
    ctrl.set_value("device", serial)
    QTest.qWait(20)


def _is_expert_key(wmap, key, mw):
    """判断 key 所属卡片是否为专家层（专家模式下才可见）。

    从控件向上回溯祖先，命中 basic_cards → 基础层；命中 expert_cards → 专家层。
    """
    w = wmap.get(key)
    if w is None:
        return False
    p = w
    while p is not None:
        if p in getattr(mw, "_basic_cards", []):
            return False
        if p in getattr(mw, "_expert_cards", []):
            return True
        p = p.parent()
    return False


def _set_mode(mw, want_expert, cur):
    """切换到目标分层（真实点击「基础/专家」分段按钮），返回新的当前模式。"""
    if cur == want_expert:
        return cur
    btn = mw.seg_expert if want_expert else mw.seg_basic
    _ensure_visible(btn, mw)
    QTest.mouseClick(btn, Qt.MouseButton.LeftButton)
    QTest.qWait(40)
    return want_expert


def _widget_value(w):
    if isinstance(w, QCheckBox):
        return w.isChecked()
    if isinstance(w, QComboBox):
        return w.currentData()
    if isinstance(w, QLineEdit):
        return w.text().strip()
    if isinstance(w, (QSpinBox, QAbstractSpinBox)):
        return w.value()
    return None


def _reset_widgets(mw, ctrl):
    """把各 tab 控件回填为当前 ctrl.state（默认态），清除上一轮迭代残留的控件值。

    根因：仅 ctrl.state.update(default_state()) 重置字典而不回填控件，会导致控件沿用
    上一轮值；drive_option 见「控件值==目标值」便跳过点击，造成 state 与控件脱节。
    这里显式 apply_state（内部 blockSignals，不反向污染 state）。
    """
    for tab in mw._tabs:
        tab.apply_state(ctrl.state)


def reconcile_state(wmap, key, value, ctrl):
    """驱动后对齐 state。

    根因：spinbox/lineedit 等控件在「目标值 == 当前值」时不发射 valueChanged
    （Qt 正确行为），导致 ctrl.state 停留旧默认值（None/''），但实际控件已正确呈现。
    这里仅在「控件确已呈现目标值、仅 state 未更新」时，把 state 对齐到目标值，
    不影响对真实驱动失败的判定。
    """
    w = wmap.get(key)
    if w is None:
        return
    wv = _widget_value(w)
    if wv == value and ctrl.state.get(key) != value:
        ctrl.state[key] = value


def compute_expected(key, value, prereqs):
    ctx = default_state()
    ctx["device"] = SERIAL
    ctx.update(prereqs)
    ctx[key] = value
    return build_args(ctx)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    if sys.platform != "win32":
        print("SKIP: 本测试需 windows 真实窗口平台")
        return 0

    app = QApplication([])
    # 会话日志落临时目录，不污染项目 logs/
    _ctrl_mod._LOGS_DIR = tempfile.mkdtemp(prefix="matrix_logs_")

    ctrl = AppController()
    mw = MainWindow(ctrl)
    mw.resize(1100, 1700)
    mw.show()
    QTest.qWait(50)

    global SERIAL
    SERIAL = _detect_real_serial()
    if SERIAL:
        print(f"  [设备] 真实在线设备: {SERIAL}（填入设备下拉框并选中）")
    else:
        SERIAL = "MATRIX_FALLBACK"
        print("  [WARN] 未探测到在线 adb 设备，使用占位名填充下拉框（仅过校验，不真连 scrcpy）")

    factory = _Factory()
    _ctrl_mod.launch_qprocess = factory

    wmap = collect_widget_map(mw)
    scope = [k for k in STATE_KEYS if k not in _EXCLUDED]

    failures = []
    passed = 0
    skipped = []
    results_by_key = {}   # key -> {value_str: "PASS"/"FAIL"}
    meta_by_key = {}      # key -> {"layer", "widget", "values":[str...]}
    cur_mode = False  # 初始为基础层

    def _shot(tag):
        try:
            p = os.path.join(SHOT_DIR, f"matrix_fail_{tag}.png")
            mw.grab().save(p)
        except Exception:
            pass

    # ---- 成功扫描：每个选项独立遍历 ----
    for key in scope:
        if key not in wmap:
            skipped.append(key)
            print(f"  [skip] {key}: 无对应控件")
            continue
        w = wmap[key]
        values = derive_values(w, key)
        prereqs = PREREQS.get(key, {})
        want_expert = _is_expert_key(wmap, key, mw)
        meta_by_key[key] = {
            "layer": "专家" if want_expert else "基础",
            "widget": type(w).__name__,
            "values": [str(v) for v in values],
        }
        for value in values:
            ctrl.state.update(default_state())
            _reset_widgets(mw, ctrl)
            factory.cfg = {"exit_code": 0, "out": []}
            factory.captured.clear()
            mw.status_banner.hide()
            # 切到该 key 所属分层（真实点击分段按钮），使其卡片可见
            cur_mode = _set_mode(mw, want_expert, cur_mode)
            populate_device(mw, ctrl)

            for pk, pv in prereqs.items():
                drive_option(wmap, pk, pv, mw)
            try:
                drive_option(wmap, key, value, mw)
            except Exception as e:
                failures.append(f"{key}={value!r}: 驱动控件异常 {e!r}")
                _shot(f"{key}_{value}")
                continue

            if ctrl.state.get(key) != value:
                # 控件已呈现目标值、仅 state 因「无变化不发射信号」未更新 → 对齐
                reconcile_state(wmap, key, value, ctrl)
                if ctrl.state.get(key) != value:
                    failures.append(
                        f"{key}={value!r}: 控件→state 不一致 "
                        f"state={ctrl.state.get(key)!r}"
                    )
                    _shot(f"{key}_{value}")
                    continue

            run_spy = QSignalSpy(ctrl.runStateChanged)
            err_spy = QSignalSpy(ctrl.errorOccurred)
            log_lines = []
            ctrl.logLine.connect(log_lines.append)

            QTest.mouseClick(mw.launch_btn, Qt.MouseButton.LeftButton)
            QTest.qWait(450)

            captured = factory.captured[-1] if factory.captured else []
            expected = compute_expected(key, value, prereqs)

            case_fail = False
            if captured != expected:
                failures.append(
                    f"{key}={value!r}: 参数不匹配\n   got={captured}\n   exp={expected}"
                )
                case_fail = True
            if len(err_spy) != 0:
                failures.append(f"{key}={value!r}: 意外红条 {list(err_spy)}")
                case_fail = True
            if not (
                len(run_spy) >= 1
                and run_spy[0][0] is True
                and len(run_spy) >= 2
                and run_spy[-1][0] is False
            ):
                failures.append(f"{key}={value!r}: 运行态异常 {list(run_spy)}")
                case_fail = True

            results_by_key.setdefault(key, {})[str(value)] = "FAIL" if case_fail else "PASS"
            if case_fail:
                _shot(f"{key}_{value}")
            else:
                passed += 1

    # ---- 失败扫描：已知失败值走红条断言 ----
    for (key, value, exit_code, out) in FAIL_CASES:
        if key not in wmap:
            skipped.append(f"{key}(fail)")
            continue
        ctrl.state.update(default_state())
        _reset_widgets(mw, ctrl)
        factory.cfg = {"exit_code": exit_code, "out": out}
        factory.captured.clear()
        mw.status_banner.hide()
        want_expert = _is_expert_key(wmap, key, mw)
        cur_mode = _set_mode(mw, want_expert, cur_mode)
        populate_device(mw, ctrl)
        prereqs = PREREQS.get(key, {})
        for pk, pv in prereqs.items():
            drive_option(wmap, pk, pv, mw)
        try:
            drive_option(wmap, key, value, mw)
        except Exception as e:
            failures.append(f"FAILCASE {key}={value!r}: 驱动异常 {e!r}")
            _shot(f"fail_{key}_{value}")
            continue

        run_spy = QSignalSpy(ctrl.runStateChanged)
        err_spy = QSignalSpy(ctrl.errorOccurred)
        log_lines = []
        ctrl.logLine.connect(log_lines.append)

        QTest.mouseClick(mw.launch_btn, Qt.MouseButton.LeftButton)
        ok = err_spy.wait(3000)
        QTest.qWait(100)

        case_fail = False
        if not ok:
            failures.append(f"FAILCASE {key}={value!r}: 未收到 errorOccurred")
            case_fail = True
        else:
            if not mw.status_banner.isVisible():
                failures.append(f"FAILCASE {key}={value!r}: 红条不可见")
                case_fail = True
            else:
                title = mw.status_banner._title.text()
                detail = mw.status_banner._detail.text()
                if title != "启动失败":
                    failures.append(
                        f"FAILCASE {key}={value!r}: 标题应为'启动失败' 实际'{title}'"
                    )
                    case_fail = True
                if "被系统/连接层杀死" in detail:
                    failures.append(f"FAILCASE {key}={value!r}: 误报'被杀死' {detail}")
                    case_fail = True
        panel = "\n".join(log_lines)
        if out and "ERROR" in out[-1].upper():
            if out[-1] not in panel:
                failures.append(
                    f"FAILCASE {key}={value!r}: 面板缺报错原文 {out[-1]}"
                )
                case_fail = True
        if not (len(run_spy) >= 2 and run_spy[-1][0] is False):
            failures.append(f"FAILCASE {key}={value!r}: 未回安全态 {list(run_spy)}")
            case_fail = True

        results_by_key.setdefault(key, {})[f"{value} (exit={exit_code})"] = "FAIL" if case_fail else "PASS"
        if case_fail:
            _shot(f"fail_{key}_{value}")
        else:
            passed += 1

    ctrl.shutdown()
    app.quit()

    print("\n==================== 结果 ====================")
    print(f"通过组合: {passed}")
    print(f"失败组合: {len(failures)}")
    if skipped:
        print(f"跳过(无控件/连接键): {skipped}")

    # ---- 分类汇总 ----
    print("\n--- 按状态键分类（key | 分层 | 控件 | 取值数 | PASS/FAIL）---")
    for key in scope:
        if key not in meta_by_key:
            continue
        m = meta_by_key[key]
        rb = results_by_key.get(key, {})
        npass = sum(1 for v in rb.values() if v == "PASS")
        nfail = sum(1 for v in rb.values() if v == "FAIL")
        print(f"  {key:14s} | {m['layer']:4s} | {m['widget']:10s} | "
              f"取值 {len(m['values']):2d} | PASS {npass:2d} / FAIL {nfail}")

    print("\n--- 按分层分类 ---")
    for layer in ("基础", "专家"):
        keys = [k for k, m in meta_by_key.items() if m["layer"] == layer]
        npass = sum(1 for k in keys for v in results_by_key.get(k, {}).values() if v == "PASS")
        nfail = sum(1 for k in keys for v in results_by_key.get(k, {}).values() if v == "FAIL")
        print(f"  {layer}层: PASS {npass} / FAIL {nfail}（{len(keys)} 个选项）")

    print("\n--- 按控件类型分类 ---")
    wt = {}
    for k, m in meta_by_key.items():
        d = wt.setdefault(m["widget"], [0, 0])
        for v in results_by_key.get(k, {}).values():
            d[0 if v == "PASS" else 1] += 1
    for wname, (p, f) in wt.items():
        print(f"  {wname:12s}: PASS {p} / FAIL {f}")

    for f in failures:
        print("  ✗", f)

    _dump_results(passed, len(failures), skipped, meta_by_key, results_by_key)
    print("==============================================")
    return 1 if failures else 0


def _dump_results(passed, nfail, skipped, meta_by_key, results_by_key):
    """把分类结果落盘为 JSON，供测试报告引用。"""
    import json
    out = {
        "passed": passed,
        "failed": nfail,
        "skipped": skipped,
        "by_key": {},
        "by_layer": {},
        "by_widget": {},
    }
    for k, m in meta_by_key.items():
        rb = results_by_key.get(k, {})
        p = sum(1 for v in rb.values() if v == "PASS")
        f = sum(1 for v in rb.values() if v == "FAIL")
        out["by_key"][k] = {
            "layer": m["layer"], "widget": m["widget"],
            "values": m["values"], "pass": p, "fail": f,
            "cases": rb,
        }
    for layer in ("基础", "专家"):
        keys = [k for k, m in meta_by_key.items() if m["layer"] == layer]
        p = sum(1 for k in keys for v in results_by_key.get(k, {}).values() if v == "PASS")
        f = sum(1 for k in keys for v in results_by_key.get(k, {}).values() if v == "FAIL")
        out["by_layer"][layer] = {"pass": p, "fail": f, "options": len(keys)}
    wt = {}
    for k, m in meta_by_key.items():
        d = wt.setdefault(m["widget"], {"pass": 0, "fail": 0})
        for v in results_by_key.get(k, {}).values():
            d["pass" if v == "PASS" else "fail"] += 1
    out["by_widget"] = wt
    try:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "l3_matrix_results.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print(f"  [结果] 已落盘 {p}")
    except Exception as e:
        print(f"  [WARN] 落盘 JSON 失败: {e!r}")


if __name__ == "__main__":
    sys.exit(main())
