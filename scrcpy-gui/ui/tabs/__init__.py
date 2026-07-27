"""scrcpy GUI 标签页包（redesign 重构后）。

统一再导出 6 个功能卡片与基类，供 ``ui.main_window`` 与测试按需导入。
布局已去 Tab：基础层 = 画质(Video) + 录制(Record)；专家层 = 音频精细(Audio) +
控制精细(Control) + 窗口定位与渲染(Window) + 副屏/其他(Display)。连接相关
（USB/无线、一键投屏、IP/端口/连接、wifiOpt）已并入 DeviceBar。
"""

from __future__ import annotations

from .audio_tab import AudioTab
from .base_tab import BaseTab
from .control_tab import ControlTab
from .display_tab import DisplayTab
from .record_tab import RecordTab
from .video_tab import VideoTab
from .window_tab import WindowTab

__all__ = [
    "BaseTab",
    "VideoTab",
    "RecordTab",
    "AudioTab",
    "ControlTab",
    "WindowTab",
    "DisplayTab",
]
