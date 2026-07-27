"""BaseTab：6 个功能标签页的基类（T4 产物，纯视图）。

职责：
- 维护 ``self._widgets``（key -> 控件）注册表，供 ``apply_state`` / ``collect_state``
  全量回填，与 ``AppController`` 的 state 字典对齐。
- ``valueChanged(key, value)`` 信号：控件变化 -> 上层（MainWindow）转发到
  ``AppController.set_value``。
- 所有控件经 ``ui.widgets`` 工厂构造；颜色 / 主题一律来自 ``ui.theme``，本类零硬编码色值。
- 不依赖 ``app`` 逻辑层（禁止 import core / app / workers）。
"""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLineEdit,
    QSpinBox,
    QWidget,
)


class BaseTab(QWidget):
    """标签页基类：注册控件 + 双向 state 回填。"""

    valueChanged = pyqtSignal(str, object)  # (key, value)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._widgets: dict[str, QWidget] = {}
        self._validators: list = []  # T6: 带 is_valid() 的内联校验控件

    # ------------------------------------------------------------------
    # 注册：把控件挂到 key 并连接其变更信号到 valueChanged
    # ------------------------------------------------------------------
    def register(self, key: str, widget: QWidget) -> None:
        """注册一个控件到 state key，并连接其变更信号到 ``valueChanged``。"""
        self._widgets[key] = widget
        if isinstance(widget, QCheckBox):
            widget.toggled.connect(lambda v, k=key: self.valueChanged.emit(k, bool(v)))
        elif isinstance(widget, QComboBox):
            widget.currentIndexChanged[int].connect(
                lambda _i, cb=widget, k=key: self.valueChanged.emit(k, cb.currentData())
            )
        elif isinstance(widget, QLineEdit):
            widget.textChanged.connect(
                lambda t, k=key: self.valueChanged.emit(k, t.strip())
            )
        elif isinstance(widget, QSpinBox):
            widget.valueChanged[int].connect(
                lambda v, k=key: self.valueChanged.emit(k, int(v))
            )
        # T6: 收集带 is_valid() 的内联校验控件，供 MainWindow 启动前拦截
        if hasattr(widget, "is_valid") and callable(getattr(widget, "is_valid")):
            self._validators.append(widget)

    # ------------------------------------------------------------------
    # 回填：把 state 写回已注册控件；缺失 key 静默跳过。
    # 全程 blockSignals，避免回填时反向触发 valueChanged 污染 controller。
    # ------------------------------------------------------------------
    def apply_state(self, state: dict) -> None:
        """把 state 写回已注册控件。"""
        for key, widget in self._widgets.items():
            if key not in state:
                continue
            v = state.get(key)
            was_blocked = widget.blockSignals(True)
            try:
                if isinstance(widget, QCheckBox):
                    widget.setChecked(bool(v))
                elif isinstance(widget, QComboBox):
                    # keyboard/mouse 在 STATE_DEFAULTS 为 bool True，
                    # build_args 接受 bool True->"uhid"，这里统一映射后回填。
                    search = v
                    if key in ("keyboard", "mouse") and isinstance(v, bool):
                        search = "uhid" if v else ""
                    idx = widget.findData(search)
                    if idx >= 0:
                        widget.setCurrentIndex(idx)
                elif isinstance(widget, QLineEdit):
                    widget.setText(str(v) if v is not None else "")
                elif isinstance(widget, QSpinBox):
                    if v is None or v == "":
                        widget.setValue(0)
                    else:
                        try:
                            widget.setValue(int(v))
                        except (TypeError, ValueError):
                            widget.setValue(0)
            finally:
                widget.blockSignals(was_blocked)

    # ------------------------------------------------------------------
    # 采集：读取已注册控件当前值到 dict
    # ------------------------------------------------------------------
    def collect_state(self) -> dict:
        """读取已注册控件当前值到 dict。"""
        out: dict = {}
        for key, widget in self._widgets.items():
            if isinstance(widget, QCheckBox):
                out[key] = widget.isChecked()
            elif isinstance(widget, QComboBox):
                out[key] = widget.currentData()
            elif isinstance(widget, QLineEdit):
                out[key] = widget.text().strip()
            elif isinstance(widget, QSpinBox):
                out[key] = widget.value()
        return out

    # ------------------------------------------------------------------
    # T6: 基础/专家分层 + 校验收集
    # ------------------------------------------------------------------
    def set_expert_mode(self, on: bool) -> None:
        """显隐专家选项容器；无专家项时为空操作（默认隐藏）。"""
        grp = getattr(self, "expert_group", None)
        if grp is not None:
            grp.setVisible(bool(on))

    def collect_validators(self) -> list:
        """返回本 Tab 注册的所有内联校验控件（带 is_valid()）。"""
        return list(self._validators)
