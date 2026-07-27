"""错误顶部红条（T6 产物，纯视图）。

``StatusBanner`` 在出错时于主布局顶部显示一条红条，内部 ``QTimer`` 保活 ≥3s 才可
手动关闭，并提供“查看日志”按钮（发射 ``logRequested``）。仅用 ui.theme 的
COLOR_* token，零裸 hex；本文件不依赖 app / core 逻辑层。
"""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal, QTimer
from PyQt6.QtWidgets import (
    QLabel,
    QPushButton,
    QHBoxLayout,
    QWidget,
)

from ui.theme import COLOR_ERROR, COLOR_TEXT, COLOR_TEXT_DIM


class StatusBanner(QWidget):
    """顶部错误红条：show_error 后保活 ≥3s，期间手动关闭无效。"""

    logRequested = pyqtSignal()  # 用户点击“查看日志”

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("status_banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(8)

        self._icon = QLabel("✖")
        self._icon.setStyleSheet(f"color:{COLOR_TEXT}; font-weight:600;")
        lay.addWidget(self._icon)

        self._title = QLabel("")
        self._title.setStyleSheet(f"color:{COLOR_TEXT}; font-weight:600;")
        lay.addWidget(self._title)

        self._detail = QLabel("")
        self._detail.setStyleSheet(f"color:{COLOR_TEXT_DIM};")
        self._detail.setWordWrap(True)
        lay.addWidget(self._detail, 1)

        self._log_btn = QPushButton("查看日志")
        self._log_btn.setObjectName("banner_log_btn")
        self._log_btn.clicked.connect(self.logRequested.emit)
        lay.addWidget(self._log_btn)

        self._close_btn = QPushButton("✕")
        self._close_btn.setObjectName("banner_close")
        self._close_btn.clicked.connect(self._on_close_clicked)
        lay.addWidget(self._close_btn)

        # 底色走 theme 的 COLOR_ERROR，零裸 hex
        self.setStyleSheet(f"background:{COLOR_ERROR}; color:{COLOR_TEXT};")

        # 保活计时器：show_error 后 ≥3s 才可手动关闭。
        # 注意：必须在 self.hide() 之前创建，否则 hide() 访问 _lock_timer 会 AttributeError。
        self._lock_timer = QTimer(self)
        self._lock_timer.setSingleShot(True)
        self._lock_timer.timeout.connect(self._unlock)
        self._unlocked = True

        self.hide()

    # ------------------------------------------------------------------
    def show_error(self, title: str, detail: str) -> None:
        """顶部显示错误红条，并在 ≥3s 内锁定手动关闭。"""
        self._title.setText(str(title))
        self._detail.setText(str(detail))
        self._unlocked = False
        self._close_btn.setEnabled(False)
        self._lock_timer.start(3000)
        super().show()

    def _unlock(self) -> None:
        self._unlocked = True
        self._close_btn.setEnabled(True)

    def _on_close_clicked(self) -> None:
        """锁定期内点击关闭无效，仅解锁后才真正隐藏。"""
        if self._unlocked:
            self.hide()

    def hide(self) -> None:  # type: ignore[override]
        """隐藏红条并复位锁定计时器。"""
        self._lock_timer.stop()
        self._unlocked = True
        self._close_btn.setEnabled(True)
        super().hide()
