"""预设面板（T5）：用下拉框 + 管理对话框替换临时的 QInputDialog 预设按钮。

硬约束：本面板绝不触碰底层数据访问、进程拉起或子进程调用，所有预设 IO 一律委托
给 AppController 的槽（save_preset / load_preset / rename_preset / delete_preset）
或 controller.presets（PresetManager）。颜色只走 ``ui.theme`` 的 COLOR_* token，无裸 hex。
"""

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.controller import AppController
from core.presets import PRESETTABLE_GROUPS, PRESETTABLE_ENV_KEYS, default_include_keys
from ui.theme import COLOR_TEXT_DIM, THEME_QSS

# key → 中文显示名（仅用于管理对话框复选框标签；IO 层仍用原始英文 key）
_KEY_LABELS: dict[str, str] = {
    # 画质
    "vcodec": "视频编码", "maxSize": "最大分辨率", "bitrate": "码率",
    "maxFps": "最高帧率", "crop": "裁剪区域", "capOri": "采集方向",
    "noVideo": "禁用视频",
    # 音频
    "audio": "启用音频", "noAudioPlay": "禁用音频播放", "acodec": "音频编码",
    "abitrate": "音频码率", "abuffer": "音频缓冲",
    # 控制
    "control": "启用控制", "otg": "OTG 模式", "keyboard": "键盘映射",
    "mouse": "鼠标映射", "gamepad": "手柄映射", "showTouches": "显示触控点",
    "turnOff": "投屏后关屏", "stayAwake": "保持唤醒", "powerOff": "断开时恢复电源",
    # 录制
    "record": "自动录制", "recPath": "录制路径", "recFmt": "录制格式",
    # 窗口
    "fullscreen": "全屏", "ontop": "置顶", "borderless": "无边框",
    "noWindow": "无窗口", "noSaver": "禁用屏保", "winTitle": "窗口标题",
    "renderFit": "渲染适配", "winX": "窗口 X", "winY": "窗口 Y",
    "winW": "窗口宽度", "winH": "窗口高度",
    # 副屏
    "displayId": "副屏编号",
}


_BLANK_LABEL = "（无预设）"


class PresetPanel(QWidget):
    """预设下拉 + 管理按钮的组合面板（T5）。

    选中下拉项时发射 ``presetChosen(str)``（预设名）；MainWindow 将其接到
    ``controller.load_preset``。所有写入（新增/删除/改名/复制/编辑）经「管理」对话框
    走 controller 表面，绝不直接读写底层。
    """

    presetChosen = pyqtSignal(str)        # 选中了某个预设名
    manageRequested = pyqtSignal()        # 点击「管理」

    def __init__(self, controller: "AppController", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller

        self._label = QLabel("预设", self)
        self._label.setStyleSheet(f"color:{COLOR_TEXT_DIM};")

        self._combo = QComboBox(self)
        self._combo.setEditable(False)
        self._combo.setMinimumWidth(140)

        self._manage_btn = QPushButton("管理", self)
        self._manage_btn.clicked.connect(self._open_manage)

        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        h.addWidget(self._label)
        h.addWidget(self._combo, 1)
        h.addWidget(self._manage_btn)

        # 选中变化 -> 发射 presetChosen（空白占位项不发射）
        self._combo.currentIndexChanged[int].connect(self._on_index_changed)

        # 初始回填 + 跟踪已加载预设（set_current 内部 blockSignals，避免回灌 load_preset）
        self.set_presets(controller.presets.list())
        self.set_current(controller.state.get("preset_name"))
        controller.stateChanged.connect(
            lambda state: self.set_current(state.get("preset_name"))
        )

    # ---------------- 公开 API ----------------
    def set_presets(self, names: list[str]) -> None:
        """重建下拉：首项为「无预设」占位，其余为真实预设名（data=name）。"""
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItem(_BLANK_LABEL, "")
        for n in names:
            if n:
                self._combo.addItem(n, n)
        self._combo.blockSignals(False)

    def set_current(self, name: str) -> None:
        """把下拉定位到 data == name 的项；name 为空（含已删活动预设）时回到空白项。"""
        self._combo.blockSignals(True)
        if not name:
            self._combo.setCurrentIndex(0)
        else:
            idx = self._combo.findData(name)
            if idx >= 0:
                self._combo.setCurrentIndex(idx)
        self._combo.blockSignals(False)

    def select_preset(self, name: str) -> None:
        """以「用户选择」语义切换下拉项；命中真实预设会发射 presetChosen。"""
        idx = self._combo.findData(name)
        if idx >= 0:
            self._combo.setCurrentIndex(idx)

    def set_preset_selectable(self, enabled: bool) -> None:
        """无线优化开启时传 enabled=False，禁用预设下拉（不可选预设）；恢复时传 True。

        仅阻断「选预设加载」这一动作；管理对话框（保存/改名/复制/删除）不受影响。
        """
        self._combo.setEnabled(bool(enabled))
        self._combo.setToolTip("" if enabled else "无线优化开启时预设不可用")

    # ---------------- 内部 ----------------
    def _on_index_changed(self, index: int) -> None:
        name = self._combo.currentData()
        if name:  # 跳过空白占位项
            self.presetChosen.emit(name)

    def _open_manage(self) -> None:
        self.manageRequested.emit()
        dlg = PresetManageDialog(self._controller, self)
        dlg.exec()
        # 对话框内任意增删改查后，同步下拉（不干扰实时视图 state）
        self.set_presets(self._controller.presets.list())
        self.set_current(self._controller.state.get("preset_name"))


class PresetManageDialog(QDialog):
    """预设 新增 / 保存（编辑）/ 另存为 / 改名 / 复制 / 删除 的对话框。

    含「设置」核心：按 ``PRESETTABLE_GROUPS`` 渲染分组字段复选框，勾选哪些
    存哪些。全部经 controller 表面；复制走 ``controller.presets``（不触发
    ``load_preset``，避免扰动当前实时视图）。
    """

    def __init__(self, controller: "AppController", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._current_name = ""  # 正在编辑的预设名（"" 表示新建）
        self._key_checks: dict[str, QCheckBox] = {}
        self._group_masters: dict[str, QCheckBox] = {}

        self.setWindowTitle("管理预设")
        self.setMinimumWidth(480)
        self.setStyleSheet(THEME_QSS)

        v = QVBoxLayout(self)
        v.setSpacing(10)

        # 预设选择（切换要编辑/查看的预设；首项「＋ 新建预设」用于新建）
        v.addWidget(QLabel("预设：", self))
        self._combo = QComboBox(self)
        self._combo.setEditable(False)
        self._combo.setMinimumWidth(220)
        self._combo.addItem("＋ 新建预设", "")
        for n in controller.presets.list():
            self._combo.addItem(n, n)
        self._combo.currentIndexChanged[int].connect(self._on_pick)
        v.addWidget(self._combo)

        # 基本信息：名称（编辑时只读）+ 描述
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("名称", self))
        self._name = QLineEdit(self)
        self._name.setReadOnly(True)
        name_row.addWidget(self._name, 1)
        v.addLayout(name_row)

        desc_row = QHBoxLayout()
        desc_row.addWidget(QLabel("描述", self))
        self._desc = QLineEdit(self)
        desc_row.addWidget(self._desc, 1)
        v.addLayout(desc_row)

        # 包含字段（= 设置核心）
        v.addWidget(QLabel("包含字段（= 设置：勾选哪些才存入此预设）", self))
        groups_widget = QWidget(self)
        gv = QVBoxLayout(groups_widget)
        gv.setContentsMargins(0, 0, 0, 0)
        for gname, keys in PRESETTABLE_GROUPS:
            gbox = QGroupBox(gname, self)
            gl = QVBoxLayout(gbox)
            master = QCheckBox("全选", self)
            gl.addWidget(master)
            grid = QGridLayout()
            for i, k in enumerate(keys):
                cb = QCheckBox(_KEY_LABELS.get(k, k), self)
                self._key_checks[k] = cb
                grid.addWidget(cb, i // 3, i % 3)
            gl.addLayout(grid)
            gv.addWidget(gbox)
            self._group_masters[gname] = master
            master.stateChanged.connect(
                lambda state, ks=keys: self._toggle_group(ks, state)
            )
        v.addWidget(groups_widget)

        # 操作按钮
        grid = QGridLayout()
        grid.setSpacing(8)
        self._save_btn = QPushButton("保存", self)
        self._updcur_btn = QPushButton("用界面更新", self)
        self._saveas_btn = QPushButton("另存为", self)
        self._ren_btn = QPushButton("改名", self)
        self._cpy_btn = QPushButton("复制", self)
        self._del_btn = QPushButton("删除", self)
        self._save_btn.clicked.connect(self._on_save)
        self._updcur_btn.clicked.connect(self._on_update_current)
        self._saveas_btn.clicked.connect(self._on_save_as)
        self._ren_btn.clicked.connect(self._on_rename)
        self._cpy_btn.clicked.connect(self._on_copy)
        self._del_btn.clicked.connect(lambda: self._on_delete())
        grid.addWidget(self._save_btn, 0, 0)
        grid.addWidget(self._updcur_btn, 0, 1)
        grid.addWidget(self._saveas_btn, 1, 0)
        grid.addWidget(self._ren_btn, 1, 1)
        grid.addWidget(self._cpy_btn, 2, 0)
        grid.addWidget(self._del_btn, 2, 1)
        v.addLayout(grid)

        self._close_btn = QPushButton("关闭", self)
        self._close_btn.clicked.connect(self.accept)
        v.addWidget(self._close_btn)

        # 默认进入「新建预设」
        self._on_pick(0)

    # ---------------- 内部 ----------------
    def _checked_keys(self) -> list[str]:
        return [k for k, cb in self._key_checks.items() if cb.isChecked()]

    def _toggle_group(self, keys: tuple[str, ...], state: int) -> None:
        checked = state != 0  # Checked/PartiallyChecked -> 全选；Unchecked -> 全不选
        for k in keys:
            self._key_checks[k].setChecked(checked)

    def _set_all_checked(self, val: bool) -> None:
        for cb in self._key_checks.values():
            cb.setChecked(val)
        for m in self._group_masters.values():
            m.setChecked(val)

    def _set_checked_from(self, params: dict) -> None:
        for k, cb in self._key_checks.items():
            cb.setChecked(k in params)

    def _sync_group_masters(self) -> None:
        """根据各分组内单个复选框的实际勾选，回写分组「全选」主控的三态。

        用 blockSignals 掐断主控 setCheckState 触发的 stateChanged 回环
        （否则会经 _toggle_group 把整组强制成同值，抹掉差异化勾选）。
        """
        for gname, keys in PRESETTABLE_GROUPS:
            cbs = [self._key_checks[k] for k in keys if k in self._key_checks]
            if not cbs:
                continue
            states = {cb.isChecked() for cb in cbs}
            master = self._group_masters[gname]
            master.blockSignals(True)
            if states == {True}:
                master.setCheckState(Qt.CheckState.Checked)
            elif states == {False}:
                master.setCheckState(Qt.CheckState.Unchecked)
            else:
                master.setCheckState(Qt.CheckState.PartiallyChecked)
            master.blockSignals(False)

    def _set_checked_except(self, excluded: set[str]) -> None:
        """勾选「配置参数」、取消勾选「环境/设备相关字段」（新建预设默认语义）。"""
        for k, cb in self._key_checks.items():
            cb.setChecked(k not in excluded)
        self._sync_group_masters()

    def _on_pick(self, index: int) -> None:
        data = self._combo.itemData(index)
        if not data:  # 新建预设
            self._current_name = ""
            self._name.setReadOnly(False)
            self._name.clear()
            self._desc.clear()
            # 配置字段默认勾选；环境/设备相关字段默认不勾（避免混入机器噪音）
            self._set_checked_except(PRESETTABLE_ENV_KEYS)
            return
        # 编辑既有预设
        self._current_name = data
        rec = self._controller.presets.load(data)
        self._name.setReadOnly(True)
        self._name.setText(data)
        if rec is not None:
            meta = rec.get("meta") or {}
            self._desc.setText(meta.get("description", ""))
            self._set_checked_from(rec.get("params") or {})
        else:
            self._desc.clear()
            # 退化分支（预设在列表但文件缺失）：与新建一致，配置默认勾、环境不勾
            self._set_checked_except(PRESETTABLE_ENV_KEYS)

    def _refresh_combo(self) -> None:
        self._combo.blockSignals(True)
        self._combo.clear()
        self._combo.addItem("＋ 新建预设", "")
        for n in self._controller.presets.list():
            self._combo.addItem(n, n)
        self._combo.blockSignals(False)
        # 回到新建态
        self._on_pick(0)

    # ---------------- 操作（均经 controller 表面） ----------------
    def _on_save(self) -> None:
        checked = self._checked_keys()
        if self._current_name:
            # 编辑既有：默认保留预设原值（from_current=False），仅改包含范围+描述
            self._controller.update_preset(
                self._current_name, checked, self._desc.text().strip()
            )
        else:
            name = self._name.text().strip()
            if not name:
                QMessageBox.warning(
                    self, "名称必填",
                    "请先填写预设名称（或在上方选择「＋ 新建预设」）。",
                )
                return
            # 新建同名预设：弹覆盖确认，避免静默覆盖（修复文档/实现脱节）
            if self._controller.presets.exists(name):
                ans = QMessageBox.question(
                    self, "覆盖预设",
                    f"预设「{name}」已存在，确定覆盖？",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if ans != QMessageBox.StandardButton.Yes:
                    return
            self._controller.save_preset(name, checked, self._desc.text().strip())
        self._refresh_combo()

    def _on_update_current(self) -> None:
        """把当前主窗口界面的勾选字段覆盖进编辑中的预设（from_current=True）。

        仅在编辑既有预设时有意义；新建态提示先选预设。
        """
        if not self._current_name:
            QMessageBox.information(
                self, "提示",
                "请先在上方选择一个既有预设，再用当前界面配置覆盖它。",
            )
            return
        checked = self._checked_keys()
        self._controller.update_preset(
            self._current_name, checked, self._desc.text().strip(), from_current=True
        )
        self._refresh_combo()

    def _on_save_as(self) -> None:
        checked = self._checked_keys()
        text, ok = QInputDialog.getText(self, "另存为", "新预设名称：")
        if ok and text.strip():
            self._controller.save_preset(
                text.strip(), checked, self._desc.text().strip()
            )
            self._refresh_combo()

    def _on_rename(self) -> None:
        if not self._current_name:
            return
        text, ok = QInputDialog.getText(
            self, "改名预设", f"「{self._current_name}」的新名称：",
            text=self._current_name,
        )
        if ok and text.strip():
            self._controller.rename_preset(self._current_name, text.strip())
            self._refresh_combo()

    def _on_copy(self) -> None:
        if not self._current_name:
            return
        text, ok = QInputDialog.getText(
            self, "复制预设", f"复制「{self._current_name}」为新名称："
        )
        if ok and text.strip():
            data = self._controller.presets.load(self._current_name)
            if data is not None:
                # 复制走 controller.presets，不触发 load_preset，避免扰动视图
                self._controller.presets.save(
                    text.strip(),
                    data.get("params", {}),
                    (data.get("meta") or {}).get("description", ""),
                )
            self._refresh_combo()

    def _on_delete(self, name: str | None = None) -> None:
        name = name or self._current_name
        if not name:
            return
        ans = QMessageBox.question(
            self, "删除预设", f"确认删除「{name}」？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if ans == QMessageBox.StandardButton.Yes:
            self._controller.delete_preset(name)
            self._refresh_combo()
