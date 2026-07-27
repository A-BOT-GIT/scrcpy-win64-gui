"""录制标签页（redesign 基础层卡片：录制）。

原 T4 把「输出文件 / 格式」藏在专家组；设计稿的 录制 卡片为基础层，
直接展示「启用录制 + 输出文件」，故拍平为单一卡片（移除 expert_group）。
纯视图，信号经 BaseTab.valueChanged 上送。
"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout

from ui.widgets import make_check, make_combo, make_group, make_line

from .base_tab import BaseTab


class RecordTab(BaseTab):
    """录制参数卡片（基础模式可见）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "录制")
        la, record = make_check("启用录制", "record")
        g.addLayout(la)
        g.addWidget(
            QLabel("仅录制不显示：勾选“窗口”页的“无窗口”并启用录制即可后台录像。")
        )

        # 输出路径 / 格式（设计稿置于基础层卡片，拍平不再藏专家组）
        row = QHBoxLayout()
        lb, rec_path = make_line("输出文件", "recPath")
        row.addLayout(lb)
        lc, rec_fmt = make_combo("格式", "recFmt", [("MP4", "mp4"), ("MKV", "mkv")])
        row.addLayout(lc)
        g.addLayout(row)

        self.register("record", record)
        self.register("recPath", rec_path)
        self.register("recFmt", rec_fmt)
        self.set_expert_mode(False)
        v.addStretch(1)
