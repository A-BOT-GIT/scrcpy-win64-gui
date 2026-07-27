"""离线配置遍历矩阵：对 app.signals.STATE_KEYS 每个键、每种取值，断言 build_args 拼出的 scrcpy 参数精确正确。

无需真实设备，立即可跑。目的：把「遍历现程序所有配置」这一需求用自动化锁死，
任何参数拼装回归都会在此暴露（含 wifiOpt 覆盖码率/分辨率、keyboard/mouse bool→uhid、
winX/Y/W/H 为 None 时跳过等边界）。

框架：从 default_state() 出发生成一个最小覆盖 state，对单键置代表值，断言期望 token 出现
（带值参数同时校验紧随其后的 value），以及默认（空/false/None）时该 token 不出现。
"""
import pytest

from app.signals import default_state
from core.launcher import build_args


def _args(**over):
    s = default_state()
    s.update(over)
    return build_args(s)


def _contains(args, flag, value=None):
    """断言 args 含 flag（可选校验其后的 value）。"""
    assert flag in args, f"期望参数缺失：{flag} | args={args}"
    if value is not None:
        idx = args.index(flag)
        assert args[idx + 1] == str(value), f"{flag} 值应为 {value}，实际 {args[idx + 1]} | args={args}"


def _absent(args, flag):
    assert flag not in args, f"不应出现参数：{flag} | args={args}"


# 默认态基线：control=True、audio=True、keyboard=True、mouse=True
BASELINE = ["--keyboard", "uhid", "--mouse", "uhid"]


def test_default_args_baseline():
    assert _args() == BASELINE


# ---------------------------------------------------------------------------
# 连接组
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("device,expect_s", [
    ("", False),
    ("abcdefg", True),
])
def test_conn_device_serial(device, expect_s):
    args = _args(device=device)
    if expect_s:
        _contains(args, "-s", device)
    else:
        _absent(args, "-s")


@pytest.mark.parametrize("ip,port,expect_str", [
    ("", "", "192.168.1.10:5555"),
    ("1.2.3.4", "", "1.2.3.4:5555"),
    ("1.2.3.4", 6666, "1.2.3.4:6666"),
])
def test_conn_tcpip(ip, port, expect_str):
    args = _args(tcpip=True, ip=ip, port=port)
    # --tcpip=ip:port 为合并 token（含 '='）
    assert f"--tcpip={expect_str}" in args, f"期望 --tcpip={expect_str} | args={args}"
    # tcpip 模式下跳过 -s device
    _absent(args, "-s")


def test_conn_display_id():
    _contains(_args(displayId=1), "--display-id", 1)
    _absent(_args(displayId=""), "--display-id")


# ---------------------------------------------------------------------------
# 画质组
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("vcodec", ["h265", "av1"])
def test_video_vcodec(vcodec):
    _contains(_args(vcodec=vcodec), "--video-codec", vcodec)
    _absent(_args(vcodec=""), "--video-codec")


@pytest.mark.parametrize("maxSize", ["1280", "1920"])
def test_video_maxsize(maxSize):
    _contains(_args(maxSize=maxSize), "-m", maxSize)
    _absent(_args(maxSize=""), "-m")


@pytest.mark.parametrize("bitrate", ["1", "2", "4", "8"])
def test_video_bitrate(bitrate):
    _contains(_args(bitrate=bitrate), "-b", f"{bitrate}M")
    _absent(_args(bitrate=""), "-b")


@pytest.mark.parametrize("maxFps", ["30", "60"])
def test_video_maxfps(maxFps):
    _contains(_args(maxFps=maxFps), "--max-fps", maxFps)
    _absent(_args(maxFps=""), "--max-fps")


@pytest.mark.parametrize("crop", ["100:200:10:20"])
def test_video_crop(crop):
    _contains(_args(crop=crop), "--crop", crop)
    _absent(_args(crop=""), "--crop")


@pytest.mark.parametrize("capOri", ["@0", "@90", "@180", "@270"])
def test_video_caporientation(capOri):
    _contains(_args(capOri=capOri), "--capture-orientation", capOri)
    _absent(_args(capOri=""), "--capture-orientation")


def test_video_novideo():
    _contains(_args(noVideo=True), "--no-video")
    _absent(_args(noVideo=False), "--no-video")


def test_video_wifiopt_overrides():
    # 开启无线优化：覆盖为 -b 2M -m 800，且不带手动 maxSize/bitrate
    args = _args(wifiOpt=True, maxSize="1920", bitrate="8")
    _contains(args, "-b", "2M")
    _contains(args, "-m", "800")
    # 手动分辨率/码率被覆盖（不应出现 1920 / 8M）
    assert "1920" not in args
    assert "8M" not in args


# ---------------------------------------------------------------------------
# 音频组
# ---------------------------------------------------------------------------
def test_audio_off():
    _contains(_args(audio=False), "--no-audio")
    _absent(_args(audio=True), "--no-audio")


def test_audio_no_playback():
    _contains(_args(noAudioPlay=True), "--no-audio-playback")
    _absent(_args(noAudioPlay=False), "--no-audio-playback")


@pytest.mark.parametrize("acodec", ["aac", "flac"])
def test_audio_codec(acodec):
    _contains(_args(acodec=acodec), "--audio-codec", acodec)
    _absent(_args(acodec=""), "--audio-codec")


def test_audio_bitrate():
    _contains(_args(abitrate=64), "--audio-bit-rate", "64K")
    _absent(_args(abitrate=""), "--audio-bit-rate")


def test_audio_buffer():
    _contains(_args(abuffer=200), "--audio-buffer", 200)
    _absent(_args(abuffer=""), "--audio-buffer")


# ---------------------------------------------------------------------------
# 控制组
# ---------------------------------------------------------------------------
def test_control_off():
    _contains(_args(control=False), "--no-control")
    _absent(_args(control=True), "--no-control")


def test_control_otg():
    _contains(_args(otg=True), "--otg")
    _absent(_args(otg=False), "--otg")


def test_control_otg_coerces_keyboard_mouse_to_aoa():
    # OTG 模式下 scrcpy 仅接受 aoa/disabled；UI 给的 uhid 必须收敛为 aoa
    args = _args(otg=True, keyboard="uhid", mouse="uhid")
    _contains(args, "--otg")
    _contains(args, "--keyboard", "aoa")
    _contains(args, "--mouse", "aoa")
    # 非 OTG 模式保持原值
    _contains(_args(keyboard="uhid"), "--keyboard", "uhid")
    _contains(_args(mouse="uhid"), "--mouse", "uhid")


@pytest.mark.parametrize("kb", [True, "uhid"])
def test_control_keyboard(kb):
    # bool True 与字符串 "uhid" 都应映射为 --keyboard uhid
    _contains(_args(keyboard=kb), "--keyboard", "uhid")


@pytest.mark.parametrize("ms", [True, "uhid"])
def test_control_mouse(ms):
    _contains(_args(mouse=ms), "--mouse", "uhid")


def test_control_gamepad():
    _contains(_args(gamepad=True), "--gamepad", "uhid")
    _absent(_args(gamepad=False), "--gamepad")


def test_control_show_touches():
    _contains(_args(showTouches=True), "--show-touches")
    _absent(_args(showTouches=False), "--show-touches")


def test_control_turn_off():
    _contains(_args(turnOff=True), "--turn-screen-off")
    _absent(_args(turnOff=False), "--turn-screen-off")


def test_control_stay_awake():
    _contains(_args(stayAwake=True), "--stay-awake")
    _absent(_args(stayAwake=False), "--stay-awake")


def test_control_power_off():
    _contains(_args(powerOff=True), "--power-off-on-close")
    _absent(_args(powerOff=False), "--power-off-on-close")


# ---------------------------------------------------------------------------
# 录制组
# ---------------------------------------------------------------------------
def test_record_default_path_and_format():
    args = _args(record=True)
    _contains(args, "--record", "record.mp4")
    _contains(args, "--record-format", "mp4")


def test_record_custom():
    args = _args(record=True, recPath="d:/a.mp4", recFmt="mkv")
    _contains(args, "--record", "d:/a.mp4")
    _contains(args, "--record-format", "mkv")


def test_record_off():
    _absent(_args(record=False), "--record")


# ---------------------------------------------------------------------------
# 窗口组
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("flag,key", [
    ("--fullscreen", "fullscreen"),
    ("--always-on-top", "ontop"),
    ("--window-borderless", "borderless"),
    ("--no-window", "noWindow"),
    ("--disable-screensaver", "noSaver"),
])
def test_window_flags(flag, key):
    _contains(_args(**{key: True}), flag)
    _absent(_args(**{key: False}), flag)


def test_window_title():
    _contains(_args(winTitle="MyScr"), "--window-title", "MyScr")
    _absent(_args(winTitle=""), "--window-title")


@pytest.mark.parametrize("renderFit", ["stretched", "unscaled"])
def test_window_render_fit(renderFit):
    _contains(_args(renderFit=renderFit), "--render-fit", renderFit)
    _absent(_args(renderFit=""), "--render-fit")


# winX/Y/W/H -> --window-x / -y / -width / -height（非简单切片映射）
_WIN_FLAG = {"winX": "window-x", "winY": "window-y", "winW": "window-width", "winH": "window-height"}


@pytest.mark.parametrize("key,val", [
    ("winX", 100), ("winY", 200), ("winW", 800), ("winH", 600),
])
def test_window_geometry(key, val):
    _contains(_args(**{key: val}), f"--{_WIN_FLAG[key]}", val)
    _absent(_args(**{key: None}), f"--{_WIN_FLAG[key]}")


# ---------------------------------------------------------------------------
# 组合：pairwise 降维抽样（覆盖多键同现，确保无相互吞参数）
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("case", [
    {"wifiOpt": True, "noVideo": True, "showTouches": True, "record": True},
    {"vcodec": "h265", "maxFps": "60", "otg": True, "fullscreen": True},
    {"noAudioPlay": True, "acodec": "aac", "ontop": True, "winTitle": "X"},
    {"turnOff": True, "stayAwake": True, "control": False, "borderless": True},
])
def test_pairwise_combo(case):
    args = _args(**case)
    # 每个开启项都应按其规则出现
    if case.get("wifiOpt"):
        _contains(args, "-b", "2M")
    if case.get("noVideo"):
        _contains(args, "--no-video")
    if case.get("showTouches"):
        _contains(args, "--show-touches")
    if case.get("record"):
        _contains(args, "--record")
    if case.get("vcodec"):
        _contains(args, "--video-codec", case["vcodec"])
    if case.get("maxFps"):
        _contains(args, "--max-fps", case["maxFps"])
    if case.get("otg"):
        _contains(args, "--otg")
    if case.get("fullscreen"):
        _contains(args, "--fullscreen")
    if case.get("noAudioPlay"):
        _contains(args, "--no-audio-playback")
    if case.get("acodec"):
        _contains(args, "--audio-codec", case["acodec"])
    if case.get("ontop"):
        _contains(args, "--always-on-top")
    if case.get("winTitle"):
        _contains(args, "--window-title", case["winTitle"])
    if case.get("turnOff"):
        _contains(args, "--turn-screen-off")
    if case.get("stayAwake"):
        _contains(args, "--stay-awake")
    if case.get("control") is False:
        _contains(args, "--no-control")
    if case.get("borderless"):
        _contains(args, "--window-borderless")
