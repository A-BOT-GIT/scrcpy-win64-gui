"""音频标签页（redesign 专家层卡片：音频精细）。

原 T4 把「音频编解码器 / 码率 / 缓冲」藏在专家组里；设计稿将它们与基础项
同处一张「音频精细」卡片，整卡仅在专家模式可见（由 MainWindow 控制显隐）。
纯视图，信号经 BaseTab.valueChanged 上送。
"""

from __future__ import annotations

from PyQt6.QtWidgets import QLabel, QHBoxLayout, QVBoxLayout

from ui.widgets import (
    make_check,
    make_combo,
    make_group,
    make_int_range_field,
)

from .base_tab import BaseTab


class AudioTab(BaseTab):
    """音频参数卡片（专家模式可见）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        g = make_group(v, "音频精细（需 Android 11+）")
        g.addWidget(
            QLabel("控制声音编解码与传输：可关闭设备声音、指定音频编解码器、"
                    "限制码率或设缓冲以降低延迟/卡顿。")
        )
        la, audio = make_check("转发音频", "audio", checked=True)
        g.addLayout(la)
        lb, no_audio_play = make_check("不播放音频（--no-audio-playback）", "noAudioPlay")
        g.addLayout(lb)

        row = QHBoxLayout()
        lc, acodec = make_combo(
            "音频编解码器", "acodec",
            [("默认 (opus)", ""), ("AAC", "aac"), ("FLAC", "flac")],
        )
        row.addLayout(lc)
        ld, abitrate = make_int_range_field("音频码率 kbps", "abitrate")
        row.addLayout(ld)
        le, abuffer = make_int_range_field("缓冲 ms", "abuffer")
        row.addLayout(le)
        g.addLayout(row)

        self.register("audio", audio)
        self.register("noAudioPlay", no_audio_play)
        self.register("acodec", acodec)
        self.register("abitrate", abitrate)
        self.register("abuffer", abuffer)
        self.set_expert_mode(False)
        v.addStretch(1)
