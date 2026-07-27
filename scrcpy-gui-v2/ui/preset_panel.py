"""预设面板：下拉选择 + 管理弹窗（列表 / 新建 / 编辑 / 复制 / 删除）。

管理弹窗内的编辑表单按 视频/音频/控制/录制/窗口/副屏 分组，分组勾选即纳入预设，
字段值与 STATE_KEYS 对齐，最终通过 controller.presets 落盘（JSON）。
"""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.controller import AppController
from app.signals import (
    STATE_KEYS_AUDIO,
    STATE_KEYS_CONTROL,
    STATE_KEYS_RECORD,
    STATE_KEYS_VIDEO,
    STATE_KEYS_WINDOW,
)
from core.presets import PRESETTABLE_KEYS
from ui.fields import make_checkbox, make_combo, make_line, read_value

# 编辑弹窗的分组字段规格：(state键, 标签, 控件构造器, 当前值)
_GROUP_FIELDS = {
    "video": {
        "label": "📹 视频",
        "keys": ["vcodec", "bitrate", "maxFps", "maxSize"],
    },
    "audio": {
        "label": "🔊 音频",
        "keys": ["acodec", "abitrate", "noAudioPlay"],
    },
    "control": {
        "label": "🎮 控制",
        "keys": ["turnOff", "stayAwake", "powerOff"],
    },
    "record": {
        "label": "⏺ 录制",
        "keys": ["recFmt", "noWindow"],
    },
    "window": {
        "label": "🪟 窗口",
        "keys": ["borderless", "ontop", "winW"],
    },
    "display": {
        "label": "🖥 副屏",
        "keys": ["displayId"],
    },
}

# 各 state 键的可选项 / 类型，用于渲染编辑表单
_FIELD_SPEC = {
    "vcodec": ("视频编解码器", "combo", [("H.265", "h265"), ("H.264", "h264"), ("AV1", "av1")]),
    "bitrate": ("码率 Mbps", "combo", [("8", "8"), ("4", "4"), ("2", "2"), ("1", "1")]),
    "maxFps": ("帧率上限", "combo", [("60", "60"), ("30", "30")]),
    "maxSize": ("最大尺寸", "combo", [("1920", "1920"), ("1280", "1280")]),
    "acodec": ("音频编解码器", "combo", [("AAC", "aac"), ("FLAC", "flac")]),
    "abitrate": ("音频码率 kbps", "line", None),
    "noAudioPlay": ("不播放音频", "check", None),
    "turnOff": ("关闭设备屏幕", "check", None),
    "stayAwake": ("保持唤醒", "check", None),
    "powerOff": ("关闭时关机", "check", None),
    "recFmt": ("录制格式", "combo", [("MP4", "mp4"), ("MKV", "mkv")]),
    "noWindow": ("无窗口（纯录制）", "check", None),
    "borderless": ("无边框", "check", None),
    "ontop": ("置顶", "check", None),
    "winW": ("窗口宽", "line", None),
    "displayId": ("显示 ID", "line", None),
}

_GROUP_ORDER = ["video", "audio", "control", "record", "window", "display"]


class PresetPanel(QWidget):
    presetChosen = pyqtSignal(str)
    manageRequested = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(QLabel("预设"))
        self.combo = QComboBox()
        self.combo.addItem("（无 / 自定义）", "")
        self.combo.currentIndexChanged.connect(
            lambda _: self.presetChosen.emit(self.combo.currentData() or "")
        )
        lay.addWidget(self.combo, 1)
        self.manageBtn = QPushButton("管理")
        self.manageBtn.setObjectName("btn_secondary")
        self.manageBtn.setProperty("btn_class", "btn_secondary")
        self.manageBtn.setCursor(self.manageBtn.cursor())
        self.manageBtn.setFixedSize(56, 32)
        self.manageBtn.clicked.connect(lambda: self.manageRequested.emit())
        lay.addWidget(self.manageBtn)

    def set_presets(self, names: list[str]) -> None:
        cur = self.combo.currentData() or ""
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItem("（无 / 自定义）", "")
        for n in names:
            self.combo.addItem(n, n)
        idx = self.combo.findData(cur)
        self.combo.setCurrentIndex(idx if idx >= 0 else 0)
        self.combo.blockSignals(False)

    def set_current(self, name: str) -> None:
        idx = self.combo.findData(name or "")
        self.combo.setCurrentIndex(idx if idx >= 0 else 0)

    def set_selectable(self, enabled: bool) -> None:
        self.combo.setEnabled(enabled)


class PresetManageDialog(QDialog):
    presetsChanged = pyqtSignal()

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self.setObjectName("manage_dialog")
        self.setWindowTitle("预设管理")
        self.setMinimumWidth(560)
        self.setStyleSheet("QDialog{background:#16161a;border:1.5px solid #3a3a45;border-radius:10px;}")
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        head.addWidget(QLabel("预设管理"))
        head.itemAt(0).widget().setObjectName("dlg_title")
        close = QPushButton("✕")
        close.setObjectName("banner_close")
        close.clicked.connect(self.reject)
        head.addStretch(1)
        head.addWidget(close)
        root.addLayout(head)

        self.list = QVBoxLayout()
        self.list.setSpacing(8)
        root.addLayout(self.list)

        # 新建预设
        newBox = QHBoxLayout()
        newBox.addWidget(QLabel("快速保存当前配置为新预设"))
        newBox.addStretch(1)
        self.newName = QLineEdit()
        self.newName.setPlaceholderText("预设名称…")
        self.newName.setFixedWidth(180)
        newBox.addWidget(self.newName)
        save = QPushButton("保存")
        save.setObjectName("launch_btn")
        save.clicked.connect(self._on_save_new)
        newBox.addWidget(save)
        root.addLayout(newBox)

        foot = QHBoxLayout()
        foot.addStretch(1)
        closeBtn = QPushButton("关闭")
        closeBtn.setObjectName("btn_secondary")
        closeBtn.clicked.connect(self.reject)
        foot.addWidget(closeBtn)
        root.addLayout(foot)

        self._build_list()

    def _build_list(self) -> None:
        # 清空
        while self.list.count():
            item = self.list.takeAt(0).widget()
            if item:
                item.deleteLater()
        names = self._controller.presets.list()
        for name in names:
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addWidget(QLabel(name))
            row.addStretch(1)
            edit = QPushButton("✎ 编辑")
            edit.setObjectName("btn_secondary")
            edit.setCursor(edit.cursor())
            edit.clicked.connect(lambda _=False, n=name: self._on_edit(n))
            copy = QPushButton("复制")
            copy.setObjectName("btn_ghost")
            copy.setCursor(copy.cursor())
            copy.clicked.connect(lambda _=False, n=name: self._on_copy(n))
            delete = QPushButton("删除")
            delete.setObjectName("btn_danger_text")
            delete.setCursor(delete.cursor())
            delete.clicked.connect(lambda _=False, n=name: self._on_delete(n))
            row.addWidget(edit)
            row.addWidget(copy)
            row.addWidget(delete)
            wrap = QWidget()
            wrap.setObjectName("dlg_group_card")
            wrap.setLayout(row)
            self.list.addWidget(wrap)
        self.list.addStretch(1)

    # —— 操作 ——
    def _on_save_new(self) -> None:
        name = self.newName.text().strip()
        if not name:
            return
        try:
            self._controller.save_preset(name, include_keys=list(PRESETTABLE_KEYS))
        except Exception as e:  # noqa: BLE001
            self._controller.errorOccurred.emit("保存预设失败", str(e))
            return
        self.newName.clear()
        self._build_list()
        self.presetsChanged.emit()

    def _on_edit(self, name: str) -> None:
        dlg = PresetEditDialog(self._controller, name, self)
        if dlg.exec():
            self._build_list()
            self.presetsChanged.emit()

    def _on_copy(self, name: str) -> None:
        loaded = self._controller.presets.load(name)
        if loaded is None:
            return
        new_name = f"{name} 副本"
        i = 1
        while self._controller.presets.exists(new_name):
            i += 1
            new_name = f"{name} 副本{i}"
        self._controller.presets.save(new_name, loaded.get("params", {}))
        self._build_list()
        self.presetsChanged.emit()

    def _on_delete(self, name: str) -> None:
        self._controller.presets.delete(name)
        self._build_list()
        self.presetsChanged.emit()


class PresetEditDialog(QDialog):
    def __init__(self, controller: AppController, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._name = name
        self.setObjectName("edit_dialog")
        self.setWindowTitle("编辑预设" if name else "新建预设")
        self.setMinimumWidth(640)
        self.setStyleSheet("QDialog{background:#16161a;border:1.5px solid #3a3a45;border-radius:12px;}")
        self._editors: dict[str, QWidget] = {}
        self._group_cbs: dict[str, QPushButton] = {}
        self._build()
        self._prefill()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        head = QHBoxLayout()
        t = QLabel(self.windowTitle())
        t.setObjectName("dlg_title")
        head.addWidget(t)
        head.addStretch(1)
        close = QPushButton("✕")
        close.setObjectName("banner_close")
        close.clicked.connect(self.reject)
        head.addWidget(close)
        root.addLayout(head)

        nameRow = QHBoxLayout()
        nameRow.addWidget(QLabel("预设名称"))
        self.nameEdit = QLineEdit(self._name)
        self.nameEdit.setPlaceholderText("输入预设名称…")
        nameRow.addWidget(self.nameEdit, 1)
        root.addLayout(nameRow)

        hint = QLabel("勾选分组即纳入预设；未勾选分组保持当前界面值不变。点开的组才展开字段。")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        grid = QVBoxLayout()
        grid.setSpacing(10)
        for g in _GROUP_ORDER:
            spec = _GROUP_FIELDS[g]
            card = QWidget()
            card.setObjectName("dlg_group_card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 10, 12, 10)
            cl.setSpacing(6)
            cb = QPushButton(spec["label"])
            cb.setObjectName("seg_item")
            cb.setCheckable(True)
            cb.toggled.connect(lambda c, card=card: card.setProperty("checked", c) or self._refresh_card_style(card))
            cl.addWidget(cb)
            self._group_cbs[g] = cb
            for key in spec["keys"]:
                label, kind, opts = _FIELD_SPEC[key]
                if kind == "combo":
                    w = make_combo(key, opts)
                elif kind == "line":
                    w = make_line(key)
                else:
                    w = make_checkbox(key, label)
                row = QHBoxLayout()
                row.setSpacing(8)
                lab = QLabel(label)
                lab.setObjectName("fld_label")
                row.addWidget(lab)
                row.addWidget(w, 1)
                cl.addLayout(row)
                self._editors[key] = w
            grid.addWidget(card)
        root.addLayout(grid)

        foot = QHBoxLayout()
        foot.addStretch(1)
        cancel = QPushButton("取消")
        cancel.setObjectName("btn_secondary")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存修改" if self._name else "创建预设")
        ok.setObjectName("launch_btn")
        ok.clicked.connect(self._on_save)
        foot.addWidget(cancel)
        foot.addWidget(ok)
        root.addLayout(foot)

    def _refresh_card_style(self, card: QWidget) -> None:
        # QSS 不支持 :has，用 property 选择器 + 强制刷新
        card.style().unpolish(card)
        card.style().polish(card)

    def _prefill(self) -> None:
        if not self._name:
            return
        loaded = self._controller.presets.load(self._name)
        if loaded is None:
            return
        params = loaded.get("params", {})
        # 按已含键反推勾选分组
        for g, spec in _GROUP_FIELDS.items():
            if any(k in params for k in spec["keys"]):
                self._group_cbs[g].setChecked(True)
        for key, w in self._editors.items():
            if key in params:
                from ui.fields import write_value
                write_value(w, params[key])

    def _on_save(self) -> None:
        name = self.nameEdit.text().strip()
        if not name:
            return
        params: dict = {}
        for g, spec in _GROUP_FIELDS.items():
            if not self._group_cbs[g].isChecked():
                continue
            for key in spec["keys"]:
                w = self._editors.get(key)
                if w is None:
                    continue
                v = read_value(w)
                if v in ("", False, None):
                    continue
                params[key] = v
        # 落盘：存在则先删后存（简单可靠）
        if self._name and self._controller.presets.exists(name):
            self._controller.presets.delete(name)
        self._controller.presets.save(name, params)
        self.accept()
