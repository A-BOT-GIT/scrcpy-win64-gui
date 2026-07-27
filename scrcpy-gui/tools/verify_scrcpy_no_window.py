"""实机验证：修复后 launch_qprocess 拉起的 scrcpy 是否仍会弹出「可见」conhost 黑窗。

判定标准（经实测校正）：
- scrcpy 是 console 子系统，被拉起时 Windows 总会创建一个 conhost 进程来托管它；
  这个 conhost 进程**一定存在**，但关键在于它的窗口是否「可见」。
- ``CREATE_NO_WINDOW`` 的作用正是让该 conhost 窗口**隐藏**（visible=0），
  用户因此看不到黑窗——这正是我们要的结果。
- 故验证只看「conhost 窗口是否可见」：有可见窗口 -> 失败；
  全隐藏/无窗口 -> 成功（后台不再闪）。
- 外壳（Git Bash / 外层 python）继承来的可见控制台与本路径无关，已通过
  「外层无控制台 + 内层 PIPE」模拟真实 --windowed GUI 来规避。
"""
import ctypes
import os
import sys
import time
import threading
import subprocess

import psutil  # noqa: E402

USER32 = ctypes.windll.user32
EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
GetWindowThreadProcessId = USER32.GetWindowThreadProcessId
IsWindowVisible = USER32.IsWindowVisible
EnumWindows = USER32.EnumWindows

_PID_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_launched_pid.txt")

CHILD = r'''
import sys, time, os, subprocess
sys.path.insert(0, r"D:/scrcpy-win64-v4.0/scrcpy-gui")
from core import launcher
proc = launcher.launch_qprocess(scrcpy_path=r"D:/scrcpy-win64-v4.0/scrcpy.exe",
                               args=["--tcpip=10.255.255.1:5555", "--no-window"])
pid = proc._proc.pid if proc._proc is not None else -1
with open(r"%s", "w") as f:
    f.write(str(pid))
time.sleep(3)
''' % _PID_FILE


def _conhosts_for(pid):
    """返回 pid 直接父级的 conhost 进程号列表。"""
    out = []
    for p in psutil.process_iter(["pid", "ppid", "name"]):
        if not p.info.get("name"):
            continue
        if "conhost" not in p.info["name"].lower():
            continue
        if p.info["ppid"] == pid:
            out.append(p.info["pid"])
    return out


def _visible_window_count(pid):
    """统计 pid 拥有的「可见顶层窗口」数。"""
    res = [0]

    def cb(hwnd, _lp):
        owner = ctypes.c_ulong(0)
        GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid:
            try:
                if IsWindowVisible(hwnd):
                    res[0] += 1
            except Exception:
                pass
        return True

    EnumWindows(EnumWindowsProc(cb), 0)
    return res[0]


def main():
    try:
        os.remove(_PID_FILE)
    except OSError:
        pass

    # 外层彻底无控制台（DEVNULL + CREATE_NO_WINDOW），等同 --windowed GUI 父进程
    child = subprocess.Popen(
        [sys.executable, "-c", CHILD],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print(f"[*] 模拟 windowed 父进程 (pid={child.pid})，其用 launch_qprocess 拉起 scrcpy ...", flush=True)

    visible = 0
    seen_conhosts = set()
    stop = threading.Event()

    def monitor():
        nonlocal visible
        while not stop.is_set():
            try:
                launched = None
                try:
                    with open(_PID_FILE) as f:
                        launched = int(f.read().strip())
                except (OSError, ValueError):
                    launched = None
                if launched:
                    for ch in _conhosts_for(launched):
                        seen_conhosts.add(ch)
                        visible += _visible_window_count(ch)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.02)

    t = threading.Thread(target=monitor, daemon=True)
    t.start()
    time.sleep(4)
    stop.set()
    t.join(timeout=2)

    try:
        child.kill()
    except Exception:  # noqa: BLE001
        pass

    print(f"[=] scrcpy 自带 conhost 进程: {len(seen_conhosts)} 个，其中可见窗口: {visible} 个", flush=True)
    if visible > 0:
        print("[=] 失败：scrcpy 仍弹出可见黑窗。", flush=True)
        sys.exit(1)
    else:
        print("[=] 成功：scrcpy 的 conhost 窗口已隐藏 -> 后台不再闪。", flush=True)


if __name__ == "__main__":
    main()
