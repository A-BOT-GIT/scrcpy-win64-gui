"""右侧命令/日志面板与运行状态视图。"""
from __future__ import annotations

import html

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QTextEdit, QVBoxLayout, QWidget


class PanelHeader(QWidget):
    def __init__(self, title: str, badge: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("panel_header")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setObjectName("panel_h")
        layout.addWidget(label)
        layout.addStretch(1)
        self.badge = QLabel(badge)
        self.badge.setObjectName("panel_badge")
        self.badge.setFixedHeight(24)
        layout.addWidget(self.badge)


class CommandPanel(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("right")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        command_header = PanelHeader("命令预览", "实时")
        layout.addWidget(command_header)
        self.cmd = QLabel("scrcpy")
        self.cmd.setObjectName("cmd")
        self.cmd.setWordWrap(True)
        self.cmd.setMinimumHeight(58)
        layout.addWidget(self.cmd)

        self.log_header = PanelHeader("实时日志", "0 行")
        layout.addWidget(self.log_header)
        self.log = LogPanel()
        self.log.linesChanged.connect(lambda count: self.log_header.badge.setText(f"{count} 行"))
        layout.addWidget(self.log, 1)

    def set_command(self, text: str) -> None:
        self.cmd.setText(text or "scrcpy")


class LogPanel(QTextEdit):
    linesChanged = pyqtSignal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("log")
        self.setReadOnly(True)
        self.setAcceptRichText(False)
        self._line_count = 0

    def append_line(self, text: str) -> None:
        escaped = html.escape(text)
        lowered = text.lower()
        color = "#D4D4DB"
        if "error" in lowered or "失败" in text or "崩溃" in text:
            color = "#F87171"
        elif "warn" in lowered or "警告" in text:
            color = "#F59E0B"
        elif "scrcpy" in lowered or "完成" in text or "已" in text:
            color = "#34D399"
        elif "info" in lowered or "提示" in text:
            color = "#9CA3AF"
        self.append(f'<span style="color:{color}">› {escaped}</span>')
        self._line_count += 1
        self.linesChanged.emit(self._line_count)


class StatusBanner(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("banner")
        self.setVisible(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 8)
        layout.setSpacing(8)
        self.text = QLabel()
        self.text.setWordWrap(True)
        layout.addWidget(self.text, 1)
        close = QPushButton("×")
        close.setObjectName("banner_close")
        close.clicked.connect(self.hide)
        layout.addWidget(close)

    def show_error(self, title: str, detail: str) -> None:
        self.text.setText(f"{title}：{detail}")
        self.setVisible(True)

    def clear(self) -> None:
        self.setVisible(False)


class Toast(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setVisible(False)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        self.label = QLabel()
        layout.addWidget(self.label)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, message: str, msec: int = 2600) -> None:
        self.label.setText(message)
        parent = self.parentWidget()
        if parent is not None:
            self.adjustSize()
            self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 24)
        self.show()
        self.raise_()
        self._timer.start(msec)
