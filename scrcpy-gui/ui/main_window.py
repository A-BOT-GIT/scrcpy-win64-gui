"""scrcpy GUI 主窗口（薄壳视图层，redesign 去 Tab 版）。

组装 TitleBar + DeviceBar（垂直卡片）+ 预设行 + [基础|专家] 分段 + 卡片滚动区
+ CommandPanel + LogPanel + 状态栏，把视图事件转发给 AppController，并把
controller 的 8 个信号接到各面板。

布局（候选 B，宽度 ≥ LAYOUT_BREAKPOINT_PX）：左列 = DeviceBar 卡片 + 预设行 +
基础|专家 分段 + 卡片滚动区；右列 = 命令预览 + 实时日志常驻侧栏。
布局（候选 A，< 断点）：上下布局，底部抽屉收纳命令/日志。

硬约束：本文件不直接调用底层 adb 或进程启动逻辑——这些全部位于 app 层
（AppController）。颜色一律走 ``ui.theme`` 的 COLOR_* token，无裸 hex。
断点常量唯一真源为 ``app.signals.LAYOUT_BREAKPOINT_PX``，禁止在此硬编码 1100。
"""

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QLabel,
    QHBoxLayout,
    QLayout,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.controller import AppController
from app.signals import EXPERT_KEY, LAYOUT_BREAKPOINT_PX
from ui.preset_panel import PresetPanel
from ui.status_banner import StatusBanner
from ui.theme import (
    COLOR_ACCENT,
    COLOR_BAR,
    COLOR_HAIRLINE,
    COLOR_TEXT_DIM,
    THEME_QSS,
)
from ui.toast import Toast
from ui.widgets import TitleBar
from ui.device_bar import DeviceBar
from ui.command_panel import CommandPanel
from ui.log_panel import LogPanel
from ui.tabs import (
    AudioTab,
    ControlTab,
    DisplayTab,
    RecordTab,
    VideoTab,
    WindowTab,
)


class CollapsibleDrawer(QWidget):
    """底部抽屉容器（候选 A 用）：折叠态仅显示标题栏，展开态承载命令/日志面板。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self._header = QPushButton("命令 / 日志  ▴")
        self._header.setObjectName("drawer_header")
        self._header.setCursor(Qt.CursorShape.PointingHandCursor)
        self._header.clicked.connect(self.toggle)
        v.addWidget(self._header)

        self._body = QWidget()
        self.body_layout = QVBoxLayout(self._body)
        self.body_layout.setContentsMargins(12, 8, 12, 8)
        self.body_layout.setSpacing(8)
        v.addWidget(self._body)

        self._expanded = True
        self._style_header()
        self.collapse()

    def _style_header(self) -> None:
        self._header.setStyleSheet(
            f"background:{COLOR_BAR}; color:{COLOR_TEXT_DIM}; "
            f"border:1px solid {COLOR_HAIRLINE}; border-radius:8px; "
            f"text-align:left; padding:8px 12px;"
        )

    def toggle(self) -> None:
        """点击标题栏：在展开/折叠间切换。"""
        if self._expanded:
            self.collapse()
        else:
            self.expand()

    def expand(self) -> None:
        """展开抽屉，显示命令/日志主体。"""
        self._body.setVisible(True)
        self._header.setText("命令 / 日志  ▾")
        self._expanded = True

    def collapse(self) -> None:
        """折叠抽屉，仅保留标题栏（候选 A 默认态）。"""
        self._body.setVisible(False)
        self._header.setText("命令 / 日志  ▴")
        self._expanded = False


class MainWindow(QMainWindow):
    """薄壳主窗口：只负责布局与信号接线，所有逻辑委托给 AppController。"""

    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self._controller = controller
        self._prev_wifi_opt = False
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint)
        self.setStyleSheet(THEME_QSS)
        self.setWindowTitle("scrcpy GUI  v4.0")
        # 初始尺寸 ≥ 断点，默认进入候选 B（左右分栏）
        self.resize(1200, 760)
        self.setMinimumWidth(800)

        # resize 去抖定时器：拖动时不频繁切换布局（120ms）
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self._on_debounced_resize)
        self._current_mode = None  # "B" / "A" / None
        self._build_layout()
        self._wire_signals()
        self._wire_controls()

        # 初始进入候选 B（依据初始宽度），把共享控件放入对应宿主
        self._apply_layout_mode(self._mode_for_width(self.width()))

        # 初始回填：把 controller 权威 state 同步到各卡片（apply_state 内部 blockSignals，
        # 不会反向污染 controller）；随后触发一次命令预览，并刷新设备列表。
        for tab in self._tabs:
            tab.apply_state(self._controller.state)
        self._apply_seg(self._controller.state.get(EXPERT_KEY, False))
        self._controller.set_value("device", self._controller.state.get("device") or "")
        self._controller.refresh_devices()
        # 初始同步一次业务状态→UI（覆盖预设可用性/分段/运行态等），避免初始态
        # 依赖控件默认值巧合（风险 B：初始 wifiOpt=True 时预设下拉应禁用）。
        self._on_state(self._controller.state)
        self._apply_run_ui(getattr(self._controller, "_proc", None) is not None)

    # ---------------- 布局 ----------------
    def _build_layout(self) -> None:
        root = QWidget()
        v = QVBoxLayout(root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        self.title_bar = TitleBar(self)
        v.addWidget(self.title_bar)

        # 错误顶部红条
        self.status_banner = StatusBanner()
        v.addWidget(self.status_banner)

        # 轻量瞬时 Toast（wifiOpt 上升沿提示）
        self.toast = Toast(self)

        # ---- 可切换主体：候选 B（左右分栏）/ 候选 A（上下 + 底部抽屉） ----
        self._body = QWidget()
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(0, 0, 0, 0)
        self._body_layout.setSpacing(0)

        # 候选 B：左列(设备栏+预设+分段+卡片) / 右列(命令+日志 常驻侧栏)
        self._split_h = QWidget()
        sh = QHBoxLayout(self._split_h)
        sh.setContentsMargins(0, 0, 0, 0)
        sh.setSpacing(10)
        self._left_col = QWidget()
        self._left_col_lay = QVBoxLayout(self._left_col)
        self._left_col_lay.setContentsMargins(12, 4, 12, 4)
        self._left_col_lay.setSpacing(8)
        self._right_col = QWidget()
        self._right_col_lay = QVBoxLayout(self._right_col)
        self._right_col_lay.setContentsMargins(12, 4, 12, 4)
        self._right_col_lay.setSpacing(8)
        sh.addWidget(self._left_col, 1)
        self._right_col.setFixedWidth(420)
        sh.addWidget(self._right_col, 0)

        # 候选 A：上(设备栏+预设+分段+卡片) / 下(底部抽屉：命令+日志，默认折叠)
        self._split_v = QWidget()
        sv = QVBoxLayout(self._split_v)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(8)
        self._top_col = QWidget()
        self._top_col_lay = QVBoxLayout(self._top_col)
        self._top_col_lay.setContentsMargins(12, 4, 12, 4)
        self._top_col_lay.setSpacing(8)
        self._drawer = CollapsibleDrawer()
        sv.addWidget(self._top_col, 1)
        sv.addWidget(self._drawer, 0)

        self._body_layout.addWidget(self._split_h)
        self._body_layout.addWidget(self._split_v)
        v.addWidget(self._body, 1)

        # ---- 共享控件 ----
        # 设备栏（垂直卡片，含 USB/无线分段、一键投屏、设备选择、条件字段）
        self.device_bar = DeviceBar(self)

        # 预设面板（左栏可见行，从旧状态栏移出）
        self.preset_panel = PresetPanel(self._controller)
        self.preset_panel.presetChosen.connect(self._controller.load_preset)

        # 基础|专家 分段（无「模式」文字标签，固定尺寸不拉伸）
        self.expert_seg = QWidget()
        self.expert_seg.setObjectName("segmented")
        self.expert_seg.setMaximumWidth(160)
        self.expert_seg.setMinimumWidth(0)
        es = QHBoxLayout(self.expert_seg)
        es.setContentsMargins(3, 3, 3, 3)
        es.setSpacing(3)
        self.seg_basic = QPushButton("基础")
        self.seg_basic.setObjectName("seg_item")
        self.seg_basic.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.seg_basic.setMinimumWidth(0)
        self.seg_basic.clicked.connect(lambda: self._set_expert_mode(False))
        self.seg_expert = QPushButton("专家")
        self.seg_expert.setObjectName("seg_item")
        self.seg_expert.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.seg_expert.setMinimumWidth(0)
        self.seg_expert.clicked.connect(lambda: self._set_expert_mode(True))
        es.addWidget(self.seg_basic)
        es.addWidget(self.seg_expert)

        # 卡片滚动区（去 Tab，平铺卡片）
        self._content = QWidget()
        self._content_lay = QVBoxLayout(self._content)
        self._content_lay.setContentsMargins(0, 0, 0, 0)
        self._content_lay.setSpacing(12)
        self.video_card = VideoTab()
        self.record_card = RecordTab()
        self.audio_card = AudioTab()
        self.control_card = ControlTab()
        self.window_card = WindowTab()
        self.display_card = DisplayTab()
        # 基础层卡片 / 专家层卡片
        self._basic_cards = [self.video_card, self.record_card]
        self._expert_cards = [
            self.audio_card, self.control_card,
            self.window_card, self.display_card,
        ]
        for card in self._basic_cards + self._expert_cards:
            self._content_lay.addWidget(card)
        self._content_lay.addStretch(1)
        self.content_scroll = QScrollArea()
        self.content_scroll.setObjectName("content_scroll")
        self.content_scroll.setWidgetResizable(True)
        self.content_scroll.setWidget(self._content)
        self._tabs = self._basic_cards + self._expert_cards

        # 命令预览 + 实时日志（右栏常驻 / 抽屉）
        self.command_panel = CommandPanel()
        self.log_panel = LogPanel()

        self.setCentralWidget(root)
        self._build_status()

    def _build_status(self) -> None:
        self.statusbar = QStatusBar()
        self.setStatusBar(self.statusbar)

        live = QWidget()
        lh = QHBoxLayout(live)
        lh.setContentsMargins(8, 0, 8, 0)
        lh.setSpacing(8)
        self.run_dot = QLabel("●")
        self.run_dot.setStyleSheet(f"color:{COLOR_TEXT_DIM};")
        lh.addWidget(self.run_dot)
        self.status_label = QLabel("已停止")
        self.status_label.setStyleSheet(f"color:{COLOR_TEXT_DIM};")
        lh.addWidget(self.status_label)
        self.statusbar.addPermanentWidget(live)

        ctrl = QWidget()
        ch = QHBoxLayout(ctrl)
        ch.setContentsMargins(8, 0, 8, 0)
        ch.setSpacing(8)
        self.stop_btn = QPushButton("停止 ■")
        self.stop_btn.setObjectName("stop_btn")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(lambda: self._controller.stop())
        ch.addWidget(self.stop_btn)
        self.launch_btn = QPushButton("启动 ▶")
        self.launch_btn.setObjectName("launch_btn")
        self.launch_btn.clicked.connect(self._on_launch)
        ch.addWidget(self.launch_btn)
        self.statusbar.addPermanentWidget(ctrl)

    # ---------------- 布局模式切换（候选 B / 候选 A） ----------------
    def _mode_for_width(self, width: int) -> str:
        """依据宽度返回布局模式：≥断点为候选 B（左右分栏），否则候选 A（上下+抽屉）。"""
        return "B" if width >= LAYOUT_BREAKPOINT_PX else "A"

    def _apply_layout_mode(self, mode: str) -> None:
        """在候选 B（左右分栏）与候选 A（上下+抽屉）之间切换，迁移共享控件到宿主。"""
        if mode == self._current_mode:
            return
        if mode == "B":
            self._reparent(self.device_bar, self._left_col_lay)
            self._reparent(self.preset_panel, self._left_col_lay)
            self._reparent(self.expert_seg, self._left_col_lay)
            self._reparent(self.content_scroll, self._left_col_lay)
            self._reparent(self.command_panel, self._right_col_lay)
            self._reparent(self.log_panel, self._right_col_lay)
            self._split_h.setVisible(True)
            self._split_v.setVisible(False)
        else:
            self._reparent(self.device_bar, self._top_col_lay)
            self._reparent(self.preset_panel, self._top_col_lay)
            self._reparent(self.expert_seg, self._top_col_lay)
            self._reparent(self.content_scroll, self._top_col_lay)
            self._reparent(self.command_panel, self._drawer.body_layout)
            self._reparent(self.log_panel, self._drawer.body_layout)
            self._split_h.setVisible(False)
            self._split_v.setVisible(True)
            self._drawer.collapse()
        self._current_mode = mode

    def _reparent(self, widget: QWidget, host_layout: QLayout) -> None:
        """把共享控件迁移到新宿主布局（保留内部文本/滚动），优先用面板的 transfer_to。"""
        parent = host_layout.parentWidget()
        transfer = getattr(widget, "transfer_to", None)
        if callable(transfer):
            transfer(parent)
        else:
            widget.setParent(parent)
        host_layout.addWidget(widget)

    # ---------------- 信号接线（controller -> 视图） ----------------
    def _wire_signals(self) -> None:
        c = self._controller
        c.commandChanged.connect(self.command_panel.set_command)
        c.logLine.connect(self.log_panel.append_line)
        c.connStateChanged.connect(self._on_conn_state)
        c.runStateChanged.connect(self._on_run_state)
        c.devicesChanged.connect(self._on_devices)
        c.errorOccurred.connect(self._on_error)
        self.status_banner.logRequested.connect(self.log_panel.setFocus)
        c.stateChanged.connect(self._on_state)
        c.statusMessage.connect(self.statusbar.showMessage)

    # ---------------- 事件转发（视图 -> controller） ----------------
    def _wire_controls(self) -> None:
        c = self._controller
        # DeviceBar 通用值变更（connMode / tcpip / wifiOpt）
        self.device_bar.valueChanged.connect(
            lambda k, val: c.set_value(k, val)
        )
        self.device_bar.deviceSelected.connect(
            lambda serial: c.set_value("device", serial)
        )
        self.device_bar.connectClicked.connect(c.connect_wireless)
        self.device_bar.autoWirelessClicked.connect(c.auto_connect_wireless)
        self.device_bar.refreshClicked.connect(c.refresh_devices)
        for tab in self._tabs:
            tab.valueChanged.connect(c.set_value)
        self.device_bar.ip_line.textChanged.connect(
            lambda t: c.set_value("ip", t.strip())
        )
        self.device_bar.port_spin.valueChanged[int].connect(
            lambda v: c.set_value("port", v)
        )

    # ---------------- 信号槽 ----------------
    def _on_conn_state(self, serial, state, msg) -> None:
        self.device_bar.set_conn_state(state)
        if msg:
            self.statusbar.showMessage(msg)

    def _apply_run_ui(self, running: bool) -> None:
        """运行态 UI 单一事实来源：集中切换「停止/启动」按钮与设备栏运行约束。

        所有「投屏运行时哪些控件启用/禁用」的绑定集中于此，新增运行态控件只改这一处，
        避免散落遗漏（B3 同类缺陷的根因）。
        """
        self.stop_btn.setEnabled(running)
        self.launch_btn.setEnabled(not running)
        self.device_bar.set_running(running)

    def _on_run_state(self, running, fps, br) -> None:
        if running:
            self.run_dot.setStyleSheet(f"color:{COLOR_ACCENT};")
            parts = ["运行中"]
            if fps:
                parts.append(f"{fps} fps")
            if br:
                parts.append(f"{br} Mbps")
            self.status_label.setText(" · ".join(parts))
            self.status_label.setStyleSheet(f"color:{COLOR_ACCENT};")
            # 运行态：统一切换「停止/启动」按钮与设备栏运行约束
            self._apply_run_ui(True)
        else:
            self.run_dot.setStyleSheet(f"color:{COLOR_TEXT_DIM};")
            self.status_label.setText("已停止")
            self.status_label.setStyleSheet(f"color:{COLOR_TEXT_DIM};")
            # 停止态：恢复「停止/启动」按钮与设备栏可用
            self._apply_run_ui(False)

    def _on_devices(self, devices, err) -> None:
        self.device_bar.set_devices(devices, err)
        if err:
            self.statusbar.showMessage(f"设备刷新失败：{err}")
        else:
            self.statusbar.showMessage(f"发现 {len(devices)} 台设备")

    def _on_error(self, title, detail) -> None:
        self.log_panel.append_line(f"✖ {title}: {detail}")
        self.statusbar.showMessage(f"{title}：{detail}")
        self.status_banner.show_error(title, detail)

    def _on_state(self, state) -> None:
        prev = self._prev_wifi_opt
        wifi_opt = bool(state.get("wifiOpt", False))
        self._prev_wifi_opt = wifi_opt
        for tab in self._tabs:
            tab.apply_state(state)
            tab.set_expert_mode(state.get(EXPERT_KEY, False))
        self._apply_seg(state.get(EXPERT_KEY, False))
        self._sync_device_bar(state)
        self.device_bar.set_conn_mode(state.get("connMode", "usb"))
        # 无线优化开启时禁用预设下拉（不可选预设），关闭后恢复
        self.preset_panel.set_preset_selectable(not wifi_opt)
        # wifiOpt 上升沿（False->True）弹 Toast 提示覆盖手动参数
        if wifi_opt and not prev:
            self.toast.show("无线优化已覆盖手动码率/分辨率")

    def _sync_device_bar(self, state) -> None:
        serial = state.get("device", "")
        idx = self.device_bar.device_combo.findData(serial)
        if idx >= 0:
            self.device_bar.device_combo.setCurrentIndex(idx)
        ip = state.get("ip")
        if ip not in (None, ""):
            self.device_bar.ip_line.setText(str(ip))
        port = state.get("port")
        if port not in (None, ""):
            try:
                self.device_bar.port_spin.setValue(int(port))
            except (TypeError, ValueError):
                pass

    # ---------------- 基础/专家 分层 ----------------
    def _set_expert_mode(self, on: bool) -> None:
        """基础/专家分段切换：写 expertMode 状态 + 同步分段视觉 + 卡片显隐。"""
        on = bool(on)
        self._controller.set_value(EXPERT_KEY, on)
        self._apply_seg(on)
        # 基础层卡片仅在基础模式可见；专家层卡片仅在专家模式可见
        for card in self._basic_cards:
            card.setVisible(not on)
        for card in self._expert_cards:
            card.setVisible(on)
        for tab in self._tabs:
            tab.apply_state(self._controller.state)
            tab.set_expert_mode(on)

    def _apply_seg(self, on: bool) -> None:
        """刷新基础/专家分段按钮的 active 态并重绘。"""
        self.seg_basic.setProperty("active", "true" if not on else "false")
        self.seg_expert.setProperty("active", "true" if on else "false")
        for b in (self.seg_basic, self.seg_expert):
            b.style().unpolish(b)
            b.style().polish(b)

    # ---------------- 启动前内联校验 ----------------
    def _on_launch(self) -> None:
        """启动前内联校验：任一校验控件非法则拦截，否则委托 controller.launch()。"""
        c = self._controller
        if c.state.get("connMode") == "wifi" and not self.device_bar.ip_line.text().strip():
            self.device_bar.ip_line.set_error("请填写无线 IP 后启动")
            self.device_bar.ip_line.setFocus()
            self.statusbar.showMessage("参数校验未通过：未填写无线 IP")
            return
        if c.state.get("connMode") == "usb" and not (self.device_bar.device_combo.currentData() or ""):
            self.statusbar.showMessage("参数校验未通过：USB 模式请先选择设备")
            self.device_bar.device_combo.setFocus()
            return
        validators = []
        for tab in self._tabs:
            validators.extend(tab.collect_validators())
        validators.append(self.device_bar.ip_line)  # IP 格式校验
        for v in validators:
            if not v.is_valid():
                try:
                    v.setFocus()
                except Exception:  # noqa: BLE001
                    pass
                self.statusbar.showMessage("参数校验未通过：请修正标红的参数")
                return
        c.launch()

    # ---------------- resize 去抖 ----------------
    def resizeEvent(self, event) -> None:
        """窗口尺寸变化：启动 120ms 去抖定时器，到期才切换布局（避免拖动抖动）。"""
        super().resizeEvent(event)
        timer = getattr(self, "_resize_timer", None)
        if timer is not None:
            timer.start(120)

    def _on_debounced_resize(self) -> None:
        """去抖到期：依据当前宽度切换候选 B / 候选 A。"""
        self._apply_layout_mode(self._mode_for_width(self.width()))

    # ---------------- 关闭 ----------------
    def closeEvent(self, event) -> None:
        self._controller.shutdown()
        super().closeEvent(event)
