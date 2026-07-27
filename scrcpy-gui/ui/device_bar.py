"""设备栏（按 redesign.html 重构为垂直卡片，纯视图）。

结构与设计稿一致：
- 「连接」标题
- USB / 无线 分段切换（在设备栏内部，发射 connMode / tcpip）
- 全宽绿色「自动无线连接投屏」按钮（主操作）
- 设备选择 chip 行（下拉 + 刷新）
- 条件区域：USB 模式显示直连提示；无线模式显示 无线 IP:端口 + 无线连接 + 无线优化预设

所有交互通过信号转发给 ``AppController``，本文件不调用 adb。
颜色一律来自 ``ui.theme`` 的 THEME_QSS / COLOR_*，无裸 hex。
"""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import make_ip_field


class DeviceBar(QWidget):
    """设备发现 + 无线连接栏（redesign 垂直卡片版）。"""

    deviceSelected = pyqtSignal(str)   # serial
    connectClicked = pyqtSignal()
    refreshClicked = pyqtSignal()
    autoWirelessClicked = pyqtSignal()       # 一键无线投屏
    valueChanged = pyqtSignal(str, object)    # (connMode / tcpip / wifiOpt)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("device_bar")

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # 「连接」区域标题
        title = QLabel("连接")
        title.setObjectName("device_bar_title")
        root.addWidget(title)

        # USB / 无线 分段切换（设备栏内部，固定尺寸不随窗口拉伸）
        seg = QWidget()
        seg.setObjectName("segmented")
        seg.setMaximumWidth(200)
        seg.setMinimumWidth(0)
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(3, 3, 3, 3)
        sl.setSpacing(3)
        self.seg_usb = QPushButton("USB")
        self.seg_usb.setObjectName("seg_item")
        self.seg_usb.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.seg_usb.setMinimumWidth(0)
        self.seg_usb.clicked.connect(lambda: self._set_mode("usb"))
        self.seg_wifi = QPushButton("无线")
        self.seg_wifi.setObjectName("seg_item")
        self.seg_wifi.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.seg_wifi.setMinimumWidth(0)
        self.seg_wifi.clicked.connect(lambda: self._set_mode("wifi"))
        sl.addWidget(self.seg_usb)
        sl.addWidget(self.seg_wifi)
        root.addWidget(seg)

        # 一键无线连接投屏：固定尺寸绿色主操作按钮（不随窗口拉伸）
        auto_wrap = QWidget()
        auto_wrap.setMaximumWidth(280)
        auto_wrap.setMinimumWidth(0)
        aw = QHBoxLayout(auto_wrap)
        aw.setContentsMargins(0, 0, 0, 0)
        self.auto_btn = QPushButton("一键无线投屏")
        self.auto_btn.setObjectName("auto_wifi_btn")
        self.auto_btn.setMinimumWidth(0)
        self.auto_btn.clicked.connect(self.autoWirelessClicked.emit)
        aw.addWidget(self.auto_btn)
        root.addWidget(auto_wrap)

        # 设备选择 chip 行
        dev_row = QHBoxLayout()
        dev_row.setSpacing(8)
        dev_row.addWidget(QLabel("设备"))
        self.device_combo = QComboBox()
        self.device_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.device_combo.setEditable(False)
        self.device_combo.addItem("（未选择）", "")
        self.device_combo.currentIndexChanged[int].connect(
            lambda _i: self.deviceSelected.emit(self.device_combo.currentData() or "")
        )
        dev_row.addWidget(self.device_combo)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refreshClicked.emit)
        dev_row.addWidget(self.refresh_btn)
        root.addLayout(dev_row)

        # USB 模式提示行（条件显示）
        self.usb_hint = QLabel("USB 直连：选中设备后直接点底部启动")
        self.usb_hint.setObjectName("conn_opt")
        root.addWidget(self.usb_hint)

        # 无线模式字段行（条件显示）：无线 IP : 端口 + 无线连接 + 无线优化预设
        self.wifi_row = QWidget()
        wr = QHBoxLayout(self.wifi_row)
        wr.setContentsMargins(0, 0, 0, 0)
        wr.setSpacing(8)
        wr.addWidget(QLabel("无线 IP"))
        row_ip, self.ip_line = make_ip_field("", "ip", placeholder="192.168.1.10")
        self.ip_line.setFixedWidth(140)
        wr.addLayout(row_ip)
        wr.addWidget(QLabel("端口"))
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(5555)
        wr.addWidget(self.port_spin)
        self.connect_btn = QPushButton("无线连接")
        self.connect_btn.clicked.connect(self.connectClicked.emit)
        wr.addWidget(self.connect_btn)
        wifi_opt_row = QHBoxLayout()
        wifi_opt_row.setSpacing(6)
        self.wifi_opt = QCheckBox("无线优化预设 (-b 2M -m 800)")
        self.wifi_opt.toggled.connect(
            lambda v: self.valueChanged.emit("wifiOpt", bool(v))
        )
        wifi_opt_row.addWidget(self.wifi_opt)
        wr.addLayout(wifi_opt_row)
        wr.addStretch(1)
        root.addWidget(self.wifi_row)

        # 连接状态小标签
        self.conn_label = QLabel("")
        self.conn_label.setFixedWidth(88)
        self.conn_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        root.addWidget(self.conn_label)

        self._conn_mode = "usb"
        self._running = False        # 投屏运行态（由 MainWindow.set_running 设置）
        self._conn_busy = False       # 无线连接忙碌态（tcpip / connecting）
        self._set_mode("usb", emit=False)   # 初始不发射（尚无 controller 监听）
        self._refresh_connect_state()

    # ------------------------------------------------------------------
    def _set_mode(self, mode: str, emit: bool = True) -> None:
        """切换 USB / 无线分段：刷新视觉 + 条件显隐 + 发射 connMode / tcpip。"""
        changed = mode != self._conn_mode
        self._conn_mode = mode
        self.seg_usb.setProperty("active", "true" if mode == "usb" else "false")
        self.seg_wifi.setProperty("active", "true" if mode == "wifi" else "false")
        for b in (self.seg_usb, self.seg_wifi):
            b.style().unpolish(b)
            b.style().polish(b)
        self.usb_hint.setVisible(mode == "usb")
        self.wifi_row.setVisible(mode == "wifi")
        self._refresh_connect_state()
        if emit and changed:
            self.valueChanged.emit("connMode", mode)
            self.valueChanged.emit("tcpip", mode == "wifi")

    # ------------------------------------------------------------------
    def set_devices(self, devices: list, err: str = "") -> None:
        """刷新设备列表（前置一个“未选择”项，data=""）。"""
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        self.device_combo.addItem("（未选择）", "")
        for serial, _status, info in devices:
            label = f"{info} ({serial})" if info else (serial or "")
            self.device_combo.addItem(label, serial)
        self.device_combo.blockSignals(False)
        if err:
            self.conn_label.setText("错误")

    def set_conn_state(self, state_str: str) -> None:
        """根据无线连接状态禁用/启用连接与一键投屏按钮，并显示小状态标签。"""
        self._conn_busy = state_str in ("tcpip", "connecting")
        self._recompute_auto_enabled()
        self._recompute_connect_enabled()
        mapping = {
            "idle": "空闲",
            "tcpip": "TCP/IP…",
            "connecting": "连接中…",
            "ready": "已就绪",
            "failed": "失败",
        }
        self.conn_label.setText(mapping.get(state_str, state_str))

    def set_running(self, running: bool) -> None:
        """投屏运行态：由 MainWindow 在 runStateChanged 时统一设置。

        运行态下「无线连接」「一键无线投屏」均强制禁用，且**不被**加载预设等任意
        状态回填（set_conn_mode / set_conn_state）覆盖——可用态的最终仲裁集中在
        ``_recompute_connect_enabled`` / ``_recompute_auto_enabled``。
        """
        self._running = bool(running)
        self._recompute_auto_enabled()
        self._recompute_connect_enabled()

    def _recompute_auto_enabled(self) -> None:
        """「一键无线投屏」可用 = 非运行态 且 非连接忙碌态。"""
        self.auto_btn.setEnabled((not self._running) and (not self._conn_busy))

    def _recompute_connect_enabled(self) -> None:
        """「无线连接」可用 = 非运行态 且 非连接忙碌态 且 已填无线 IP。"""
        wifi_empty = self._conn_mode == "wifi" and not self.ip_line.text().strip()
        self.connect_btn.setEnabled(
            (not self._running) and (not self._conn_busy) and (not wifi_empty)
        )

    def set_conn_mode(self, mode: str) -> None:
        """由 MainWindow 在状态回填时同步连接模式（仅视觉 + 可用态，不回灌 controller）。"""
        self._set_mode(mode or "usb", emit=False)
        self._refresh_connect_state()

    # ------------------------------------------------------------------
    def _refresh_connect_state(self) -> None:
        """按当前连接模式 + IP 是否为空，决定无线连接按钮占位提示，并交由
        ``_recompute_connect_enabled`` 统一仲裁可用态（叠加运行态/连接忙碌态）。"""
        wifi_empty = self._conn_mode == "wifi" and not self.ip_line.text().strip()
        if wifi_empty:
            self.ip_line.setPlaceholderText("请填写无线 IP")
        else:
            self.ip_line.setPlaceholderText("192.168.1.10")
        self._recompute_connect_enabled()
