"""控制标签页（redesign 专家层卡片：控制精细）。

原 T4 把「游戏手柄 / 触摸点 / 息屏 / 唤醒 / 关机」藏在专家组；设计稿将它们
与基础项同处一张「控制精细」卡片，整卡仅在专家模式可见。
纯视图，信号经 BaseTab.valueChanged 上送。
"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout

from ui.widgets import make_check, make_combo, make_group

from .base_tab import BaseTab


class ControlTab(BaseTab):
    """控制参数卡片（专家模式可见）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "控制精细")
        g.addWidget(
            QLabel("精细调校输入与外设：键鼠/触控映射、手柄、OTG 直连、常亮与熄屏策略。")
        )
        la, control = make_check("启用控制", "control", checked=True)
        g.addLayout(la)
        lb, otg = make_check("OTG 模式（无需投屏）", "otg")
        g.addLayout(lb)

        row = QHBoxLayout()
        lc, keyboard = make_combo(
            "键盘模拟", "keyboard",
            [("SDK (默认)", ""), ("UHID (物理键盘)", "uhid")],
        )
        row.addLayout(lc)
        ld, mouse = make_combo(
            "鼠标模拟", "mouse",
            [("SDK (默认)", ""), ("UHID (物理鼠标)", "uhid")],
        )
        row.addLayout(ld)
        g.addLayout(row)

        le, gamepad = make_check("游戏手柄", "gamepad")
        g.addLayout(le)
        lf, show_touches = make_check("显示触摸点", "showTouches")
        g.addLayout(lf)
        lg, turn_off = make_check("关闭设备屏幕", "turnOff")
        g.addLayout(lg)
        lh, stay_awake = make_check("保持唤醒", "stayAwake")
        g.addLayout(lh)
        li, power_off = make_check("关闭时关机", "powerOff")
        g.addLayout(li)
        g.addWidget(
            QLabel("提示：小米等机型若报 INJECT_EVENTS 权限，需在开发者选项开启"
                    "“USB 调试（安全设置）”并重启。")
        )

        self.register("control", control)
        self.register("otg", otg)
        self.register("keyboard", keyboard)
        self.register("mouse", mouse)
        self.register("gamepad", gamepad)
        self.register("showTouches", show_touches)
        self.register("turnOff", turn_off)
        self.register("stayAwake", stay_awake)
        self.register("powerOff", power_off)
        self.set_expert_mode(False)
        v.addStretch(1)
