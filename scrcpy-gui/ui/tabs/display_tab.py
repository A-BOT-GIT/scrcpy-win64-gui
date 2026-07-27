"""副屏/其他标签页（redesign 专家层卡片）。

仅保留「指定显示 ID」一项（原 ConnectionTab 的专家组），其余连接逻辑已并入
DeviceBar。纯视图，颜色走 ui.theme，信号经 BaseTab.valueChanged 上送。
"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QVBoxLayout

from ui.widgets import make_group, make_int_range_field

from .base_tab import BaseTab


class DisplayTab(BaseTab):
    """副屏 / 其他参数卡片（专家模式可见）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "副屏 / 其他")
        la, display_id = make_int_range_field(
            "指定显示 ID (--display-id)", "displayId"
        )
        g.addLayout(la)
        g.addWidget(
            QLabel("多屏设备可选副屏（副屏控制需 Android 10+）。")
        )

        self.register("displayId", display_id)
        self.set_expert_mode(False)
        v.addStretch(1)
