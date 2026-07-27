"""轻量瞬时 Toast（T6 产物，纯视图）。

``Toast.show(text)`` 显示一条提示，约 2.5s 后自动消失。仅用 ui.theme 的 COLOR_*
token，零裸 hex；作为 MainWindow 的子控件浮动显示，不依赖 app / core 逻辑层。
"""

from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QLabel, QHBoxLayout, QWidget

from ui.theme import COLOR_BORDER, COLOR_CARD, COLOR_TEXT


class Toast(QWidget):
    """瞬时提示条：show(text) 后约 2.5s 自动隐藏。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(8)
        self._label = QLabel("")
        self._label.setStyleSheet(f"color:{COLOR_TEXT};")
        lay.addWidget(self._label)
        self.setStyleSheet(
            f"background:{COLOR_CARD}; color:{COLOR_TEXT}; "
            f"border:1px solid {COLOR_BORDER}; border-radius:8px;"
        )
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)
        self.hide()

    def show(self, text: str = "") -> None:  # type: ignore[override]
        """显示提示并设置 2.5s 后自动消失；定位到父窗口底部居中。"""
        self._label.setText(str(text))
        self.adjustSize()
        parent = self.parentWidget()
        if parent is not None and parent.rect().width() > 0:
            pr = parent.rect()
            x = max(0, (pr.width() - self.width()) // 2)
            y = max(0, pr.height() - self.height() - 24)
            self.move(x, y)
        self.raise_()
        super().show()
        self._timer.start(2500)

    def hide(self) -> None:  # type: ignore[override]
        """隐藏提示并停止自动消失计时器。"""
        self._timer.stop()
        super().hide()
