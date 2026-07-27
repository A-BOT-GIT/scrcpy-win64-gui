"""显示标签页（T4）—— 对齐 redesign.html：画质卡片全部字段为下拉菜单。"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout

from ui.widgets import (
    make_check,
    make_combo,
    make_group,
)

from .base_tab import BaseTab


class VideoTab(BaseTab):
    """视频画质参数页（全部字段为 QComboBox 下拉，对齐 demo <select>）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "视频")
        row = QHBoxLayout()
        la, vcodec = make_combo(
            "视频编解码器", "vcodec",
            [("默认 (h264)", ""), ("H.265", "h265"), ("AV1", "av1")],
        )
        row.addLayout(la)
        lb, maxSize = make_combo(
            "最大尺寸 (-m)", "maxSize",
            [("1080p (1920×1080)", "1920"), ("720p (1280×720)", "1280"),
             ("不限制", "")],
        )
        row.addLayout(lb)
        lc, bitrate = make_combo(
            "码率 Mbps (-b)", "bitrate",
            [("默认 (8M)", "8"), ("4 Mbps", "4"), ("2 Mbps", "2"),
             ("1 Mbps", "1"), ("自定义", "")],
        )
        row.addLayout(lc)
        ld, maxFps = make_combo(
            "帧率上限", "maxFps",
            [("60 fps", "60"), ("30 fps", "30"), ("不限制", "")],
        )
        row.addLayout(ld)
        g.addLayout(row)

        row2 = QHBoxLayout()
        le, crop = make_combo(
            "裁剪 W:H:X:Y (--crop)", "crop",
            [("不裁剪（全屏）", "")],
        )
        row2.addLayout(le)
        lf, capOri = make_combo(
            "捕获方向(锁定)", "capOri",
            [("不锁定", ""), ("@0 竖", "@0"), ("@90", "@90"),
             ("@180", "@180"), ("@270", "@270")],
        )
        row2.addLayout(lf)
        g.addLayout(row2)

        lg, noVideo = make_check("关闭视频（仅音频）", "noVideo")
        g.addLayout(lg)
        g.addWidget(
            QLabel("提示：降低分辨率可显著提升性能（如 -m 1024）。H.265 画质更好，H.264 延迟更低。")
        )

        self.register("vcodec", vcodec)
        self.register("maxSize", maxSize)
        self.register("bitrate", bitrate)
        self.register("maxFps", maxFps)
        self.register("crop", crop)
        self.register("capOri", capOri)
        self.register("noVideo", noVideo)
        self.set_expert_mode(False)
        v.addStretch(1)
