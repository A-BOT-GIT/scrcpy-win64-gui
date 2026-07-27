"""窗口标签页（redesign 专家层卡片：窗口定位与渲染）。

原 T4 把「无窗口 / 屏保 / 标题 / 适配 / 位置尺寸」藏在专家组；设计稿将它们
与基础项同处一张「窗口定位与渲染」卡片，整卡仅在专家模式可见。
纯视图，信号经 BaseTab.valueChanged 上送。
"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout

from ui.widgets import (
    make_check,
    make_combo,
    make_group,
    make_int_range_field,
    make_line,
)

from .base_tab import BaseTab


class WindowTab(BaseTab):
    """窗口参数卡片（专家模式可见）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "窗口定位与渲染")
        g.addWidget(
            QLabel("设定镜像窗口的形态与位置：全屏/置顶/无边框、自定义标题、"
                    "渲染适配算法、固定坐标与尺寸。")
        )
        la, fullscreen = make_check("启动即全屏 (-f)", "fullscreen")
        g.addLayout(la)
        lb, ontop = make_check("置顶", "ontop")
        g.addLayout(lb)
        lc, borderless = make_check("无边框", "borderless")
        g.addLayout(lc)
        ld, no_window = make_check("无窗口（仅录制/音频）", "noWindow")
        g.addLayout(ld)
        le, no_saver = make_check("禁用屏保", "noSaver")
        g.addLayout(le)

        row = QHBoxLayout()
        lf, win_title = make_line("窗口标题", "winTitle")
        row.addLayout(lf)
        lg, render_fit = make_combo(
            "渲染适配", "renderFit",
            [("letterbox", ""), ("stretched", "stretched"), ("unscaled", "unscaled")],
        )
        row.addLayout(lg)
        g.addLayout(row)

        row2 = QHBoxLayout()
        lh, win_x = make_int_range_field("X", "winX")
        row2.addLayout(lh)
        li, win_y = make_int_range_field("Y", "winY")
        row2.addLayout(li)
        lj, win_w = make_int_range_field("宽", "winW")
        row2.addLayout(lj)
        lk, win_h = make_int_range_field("高", "winH")
        row2.addLayout(lk)
        g.addLayout(row2)

        self.register("fullscreen", fullscreen)
        self.register("ontop", ontop)
        self.register("borderless", borderless)
        self.register("noWindow", no_window)
        self.register("noSaver", no_saver)
        self.register("winTitle", win_title)
        self.register("renderFit", render_fit)
        self.register("winX", win_x)
        self.register("winY", win_y)
        self.register("winW", win_w)
        self.register("winH", win_h)
        self.set_expert_mode(False)
        v.addStretch(1)
