"""日志面板（T4 产物，纯视图）。

只读 ``QPlainTextEdit`` + 标题栏（标题 + 清空按钮）。挂载 ``LogHighlighter``
（来自 ``ui.widgets``）做级别着色；自身只 ``append_line``，不解析日志。
日志行数上限 1000（与旧实现一致），避免长时运行内存膨胀。
"""

from __future__ import annotations

from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.widgets import LogHighlighter


class LogPanel(QWidget):
    """实时日志面板。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 8, 12, 8)
        v.setSpacing(6)

        hdr = QHBoxLayout()
        hdr.addWidget(QLabel("实时日志（scrcpy 控制台）"))
        hdr.addStretch(1)
        self.clear_btn = QPushButton("清空")
        self.clear_btn.clicked.connect(self.clear)
        hdr.addWidget(self.clear_btn)
        v.addLayout(hdr)

        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(160)
        self._hl = LogHighlighter(self.log_view.document())
        v.addWidget(self.log_view)

    def append_line(self, line: str) -> None:
        """追加一行日志，超过 1000 行则裁剪最旧的行。"""
        self.log_view.appendPlainText(line)
        doc = self.log_view.document()
        if doc.blockCount() > 1000:
            cursor = self.log_view.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.Start)
            cursor.movePosition(
                QTextCursor.MoveOperation.NextBlock,
                QTextCursor.MoveMode.KeepAnchor,
                doc.blockCount() - 1000,
            )
            cursor.removeSelectedText()
            self.log_view.setTextCursor(cursor)

    def clear(self) -> None:
        """清空日志。"""
        self.log_view.clear()

    def transfer_to(self, parent: "QWidget | None") -> None:
        """切换到新宿主（左右侧栏 / 底部抽屉）时调用，保留日志文本与滚动位置。

        ``MainWindow`` 在布局切换时会调用本方法把面板 ``setParent`` 到新容器；
        内部 ``QPlainTextEdit`` 的文档与滚动位置均被保留，历史日志不丢。
        """
        scroll = self.log_view.verticalScrollBar().value()
        self.setParent(parent)
        self.log_view.verticalScrollBar().setValue(scroll)
