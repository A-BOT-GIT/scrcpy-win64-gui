"""冒烟：启动新打包的 scrcpy-gui.exe，确认能起来且不崩溃、自身无 conhost。"""
import subprocess
import sys
import time

import psutil

EXE = r"D:/scrcpy-win64-v4.0/scrcpy-gui/dist/scrcpy-gui.exe"
p = subprocess.Popen([EXE])
print(f"[*] 启动 exe pid={p.pid}，等待 6s ...", flush=True)
time.sleep(6)
alive = psutil.pid_exists(p.pid)
has_con = False
try:
    for c in psutil.Process(p.pid).children(recursive=True):
        if c.name() and "conhost" in c.name().lower():
            has_con = True
except Exception as e:  # noqa: BLE001
    print("  check err:", e, flush=True)
print(f"[=] exe 存活: {alive}   自身 conhost 子进程: {has_con}", flush=True)
p.kill()
print("[*] 已结束冒烟进程", flush=True)
