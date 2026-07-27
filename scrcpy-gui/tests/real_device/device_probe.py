"""真机测试统一设施：二进制发现、设备发现、配置遍历事实来源、adb Oracle。

整合点（与 config_walker / pytest real_device 共用，单一事实来源）：
- find_adb() / find_scrcpy()：绝对路径优先（env > 发布包根 adb.exe/scrcpy.exe > PATH）
- list_online_devices() / DeviceProbe：真机探针 Oracle（show_touches / 息屏 / 录制落盘等）
- CONFIG_OPTIONS：穷举（config_walker 逐键逐选项用）
- REPRESENTATIVE_CASES：代表值（pytest real_device 验收用）

发布包根推算：scrcpy-gui/tests/real_device -> ../../.. -> D:\\scrcpy-win64-v4.0
（该目录含 adb.exe / scrcpy.exe）
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

_HERE = Path(__file__).resolve().parent                 # scrcpy-gui/tests/real_device
RELEASE_ROOT = _HERE.parent.parent.parent               # D:\scrcpy-win64-v4.0（发布包根）


def find_adb() -> str:
    """返回可用的 adb 路径：环境变量 > 发布包根 adb.exe > PATH。"""
    env = os.environ.get("ADB")
    if env:
        return env
    cand = RELEASE_ROOT / "adb.exe"
    if cand.is_file():
        return str(cand)
    found = shutil.which("adb")
    if found:
        return found
    return "adb"


def find_scrcpy() -> str:
    """返回可用的 scrcpy 路径：环境变量 > 发布包根 scrcpy.exe > core.launcher 回退。"""
    env = os.environ.get("SCRCPY")
    if env:
        return env
    cand = RELEASE_ROOT / "scrcpy.exe"
    if cand.is_file():
        return str(cand)
    try:
        from core.launcher import find_scrcpy as _fs
        p = _fs()
        if p:
            return p
    except Exception:
        pass
    return "scrcpy"


def adb(*args: str, serial: str = "", timeout: int = 20) -> str:
    """执行 adb 命令，返回合并后的 stdout（去尾换行）。serial 为空则不加 -s。"""
    exe = find_adb()
    cmd = [exe]
    if serial:
        cmd += ["-s", serial]
    cmd += list(args)
    try:
        out = subprocess.run(
            cmd, capture_output=True, encoding="utf-8", errors="replace",
            timeout=timeout,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return ""
    return (out.stdout or "") + (out.stderr or "")


def list_online_devices() -> list[str]:
    """返回在线设备 serial 列表（跳过 offline/unauthorized）。"""
    txt = adb("devices")
    serials = []
    for line in txt.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            serials.append(parts[0])
    return serials


def sdk_version(serial: str = "") -> int:
    out = adb("shell", "getprop", "ro.build.version.sdk", serial=serial)
    try:
        return int(out.strip())
    except ValueError:
        return 0


# ———————————————————————————————————————————————————————————————————————
# 配置遍历事实来源（单一来源：config_walker 与 pytest real_device 共用）
# ———————————————————————————————————————————————————————————————————————

# 连接逻辑键：非 scrcpy 参数或仅由连接流程控制，遍历时固定/跳过
SKIP_CONN_LOGIC = {"device", "connMode", "preset_name", "expertMode"}
# 有持久副作用、自动测试不安全：不实际拉起，标注需人工验证
SKIP_SAFE = {"powerOff", "turnOff"}

# 穷举：每个 state 键的代表取值 (label, value)，bool 键只列非默认态
CONFIG_OPTIONS = {
    # 画质
    "wifiOpt": [("on", True)],
    "vcodec": [("h264", "h264"), ("h265", "h265"), ("av1", "av1"), ("bad", "vp9")],
    "maxSize": [("800", "800"), ("1280", "1280"), ("1920", "1920"), ("bad", "big")],
    "bitrate": [("2M", "2"), ("8M", "8"), ("16M", "16"), ("bad", "fast")],
    "maxFps": [("30", "30"), ("60", "60"), ("120", "120"), ("bad", "many")],
    "crop": [("800x600@0,0", "800:600:0:0"), ("1080x1080@100,100", "1080:1080:100:100"), ("bad", "badcrop")],
    "capOri": [("@0", "@0"), ("@90", "@90"), ("@180", "@180"), ("@270", "@270"), ("bad", "diagonal")],
    "noVideo": [("on", True)],
    # 音频
    "audio": [("off", False)],
    "noAudioPlay": [("on", True)],
    "acodec": [("opus", "opus"), ("aac", "aac"), ("flac", "flac"), ("bad", "mp3")],
    "abitrate": [("64K", "64"), ("128K", "128"), ("192K", "192"), ("bad", "loud")],
    "abuffer": [("50", "50"), ("200", "200"), ("1000", "1000"), ("bad", "tiny")],
    # 控制
    "control": [("off", False)],
    "otg": [("on", True)],
    "keyboard": [("", ""), ("uhid", "uhid")],
    "mouse": [("", ""), ("uhid", "uhid")],
    "gamepad": [("on", True)],
    "showTouches": [("on", True)],
    "stayAwake": [("on", True)],
    # 录制
    "record": [("on", True)],
    "recFmt": [("mp4", "mp4"), ("mkv", "mkv"), ("bad", "avi")],
    "recPath": [("custom", "CONFIG_WALKER_REC_TMP")],
    # 窗口
    "fullscreen": [("on", True)],
    "ontop": [("on", True)],
    "borderless": [("on", True)],
    "noWindow": [("on", True)],
    "winTitle": [("custom", "配置遍历测试窗口")],
    "renderFit": [("letterbox", "letterbox"), ("stretched", "stretched"), ("unscaled", "unscaled"), ("bad", "foo")],
    "noSaver": [("on", True)],
    "winX": [("100", 100), ("bad", "xx")],
    "winY": [("200", 200), ("bad", "yy")],
    "winW": [("800", 800), ("bad", "ww")],
    "winH": [("600", 600), ("bad", "hh")],
    # 连接（特殊处理见 build_cases）
    "tcpip": [("on", True)],
    "ip": [("bad", "999.1.1.1")],
    "port": [("6666", 6666), ("bad", "abc")],
    "displayId": [("0", "0"), ("1", "1"), ("2", "2")],
}

# 代表值：pytest real_device 验收用（每个键一个代表态，含必要的组合键）
REPRESENTATIVE_CASES = [
    {"wifiOpt": True},
    {"vcodec": "h265"},
    {"vcodec": "av1"},
    {"maxSize": "1280"},
    {"maxSize": "1920"},
    {"bitrate": "1"},
    {"bitrate": "8"},
    {"maxFps": "30"},
    {"maxFps": "60"},
    {"crop": "100:200:10:20"},
    {"capOri": "@90"},
    {"noVideo": True},
    {"noAudioPlay": True},
    {"acodec": "aac"},
    {"acodec": "flac"},
    {"abitrate": 64},
    {"abuffer": 200},
    {"otg": True},
    {"keyboard": "uhid"},
    {"mouse": "uhid"},
    {"gamepad": True},
    {"showTouches": True},
    {"stayAwake": True},
    {"powerOff": True},
    {"record": True, "recPath": "rd_smoke.mp4", "recFmt": "mp4"},
    {"fullscreen": True},
    {"ontop": True},
    {"borderless": True},
    {"noWindow": True},
    {"noSaver": True},
    {"winTitle": "RDSmoke", "renderFit": "stretched"},
    {"winX": 100, "winY": 100, "winW": 640, "winH": 480},
]


class DeviceProbe:
    """针对单台设备的可观测探针集合。"""

    def __init__(self, serial: str):
        self.serial = serial

    # —— 投屏进程 ——
    def scrcpy_running(self) -> bool:
        try:
            out = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq scrcpy.exe", "/NH", "/FO", "CSV"],
                capture_output=True, encoding="utf-8", errors="replace",
            ).stdout or ""
        except (subprocess.SubprocessError, OSError):
            return False
        return "scrcpy.exe" in out

    # —— 唤醒态 ——
    def wakefulness(self) -> str:
        out = adb("shell", "dumpsys", "power", serial=self.serial)
        for line in out.splitlines():
            line = line.strip()
            if line.startswith("mWakefulness="):
                return line.split("=", 1)[1].strip()
        return ""

    # —— 触摸点overlay ——
    def show_touches(self) -> str:
        return adb("shell", "settings", "get", "system", "show_touches",
                   serial=self.serial).strip()

    # —— 录制文件 ——
    def record_file_ok(self, path: str) -> bool:
        from pathlib import Path as _P
        p = _P(path)
        try:
            return p.exists() and p.stat().st_size > 0
        except OSError:
            return False

    # —— 无线连接是否在线 ——
    def wireless_online(self, ip: str, port: int = 5555) -> bool:
        return f"{ip}:{port}" in list_online_devices()

    # —— 窗口标题（依赖 pywin32；缺失则降级返回空串）——
    def window_title_present(self, title: str) -> bool:
        try:
            import win32gui  # type: ignore
        except ImportError:
            return False

        found = False

        def _enum(hwnd, _):
            nonlocal found
            if win32gui.IsWindowVisible(hwnd):
                if title in (win32gui.GetWindowText(hwnd) or ""):
                    found = True

        win32gui.EnumWindows(_enum, None)
        return found
