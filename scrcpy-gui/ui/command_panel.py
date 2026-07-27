"""命令预览面板（T4 产物，纯视图）。

只读 ``QPlainTextEdit``（底色由 THEME_QSS 的 COLOR_PANEL 提供）+ 复制按钮。
接收 controller ``commandChanged`` 信号写入文本，自身不拼装任何命令。
"""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class CommandPanel(QWidget):
    """实时命令预览面板。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("命令预览（实时拼装）"))
        hdr.addStretch(1)
        self.copy_btn = QPushButton("复制")
        self.copy_btn.clicked.connect(self.copy)
        hdr.addWidget(self.copy_btn)
        v.addLayout(hdr)

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumHeight(70)
        v.addWidget(self.view)

    def set_command(self, text: str) -> None:
        """写入命令预览文本（由 controller.commandChanged 调用）。"""
        self.view.setPlainText(text)

    def copy(self) -> None:
        """复制当前命令到系统剪贴板。"""
        QApplication.clipboard().setText(self.view.toPlainText())

    def transfer_to(self, parent: "QWidget | None") -> None:
        """切换到新宿主（左右侧栏 / 底部抽屉）时调用，保留命令文本与滚动位置。

        ``MainWindow`` 在布局切换时会调用本方法把面板 ``setParent`` 到新容器；
        内部 ``QPlainTextEdit`` 的文档与滚动位置均被保留，命令预览不丢。
        """
        scroll = self.view.verticalScrollBar().value()
        self.setParent(parent)
        self.view.verticalScrollBar().setValue(scroll)
