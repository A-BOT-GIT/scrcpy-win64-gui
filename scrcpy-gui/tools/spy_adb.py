"""实机抓取：复现 GUI 周期性 adb 轮询，并扫描产生的进程。

目的：确认“后台一闪而过的命令行窗口”到底是什么程序。
- 模拟 app/controller.py 的周期行为：反复调用 core.adb.list_devices()
- 同时用 psutil 高频扫描，捕获产生的进程（adb / conhost）
- conhost.exe 是每个“有控制台窗口”的子进程的宿主，即黑框本身
"""
import os
import sys
import time
import threading

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPT_DIR)  # scrcpy-gui
sys.path.insert(0, ROOT)

import psutil  # noqa: E402
import core.adb as adb  # noqa: E402

seen = {}
lock = threading.Lock()
stop = threading.Event()


def scanner():
    known = set()
    while not stop.is_set():
        try:
            for p in psutil.process_iter(
                ["pid", "ppid", "name", "exe", "cmdline", "create_time"]
            ):
                info = p.info
                name = (info.get("name") or "").lower()
                cmd = " ".join(info.get("cmdline") or [])
                if "adb" in name or "adb" in cmd.lower() or "conhost" in name:
                    pid = info["pid"]
                    if pid not in known:
                        known.add(pid)
                        with lock:
                            seen[pid] = {
                                "pid": pid,
                                "ppid": info.get("ppid"),
                                "name": info.get("name"),
                                "exe": info.get("exe"),
                                "cmd": cmd,
                                "t": info.get("create_time"),
                            }
        except Exception:
            pass
        time.sleep(0.03)


t = threading.Thread(target=scanner, daemon=True)
t.start()

print("[*] 模拟 GUI 周期刷新设备列表（调用 core.adb.list_devices）...", flush=True)
for i in range(12):
    try:
        devs, err = adb.list_devices()
    except Exception as e:  # noqa: BLE001
        print("  list_devices err:", e, flush=True)
    time.sleep(1.2)

stop.set()
t.join(timeout=2)

with lock:
    rows = list(seen.values())

print(f"\n[+] 捕获到相关进程 {len(rows)} 个：", flush=True)
adb_count = 0
conhost_count = 0
for r in sorted(rows, key=lambda x: x["t"] or 0):
    nm = (r["name"] or "").lower()
    if "conhost" in nm:
        conhost_count += 1
    if "adb" in nm or "adb" in r["cmd"].lower():
        adb_count += 1
    print(f"  pid={r['pid']:>6} ppid={r['ppid']:>6} name={r['name']}", flush=True)
    print(f"         exe={r['exe']}", flush=True)
    print(f"         cmd={r['cmd']!r}", flush=True)

print(f"\n[=] adb.exe 进程出现: {adb_count} 次", flush=True)
print(f"[=] conhost.exe (黑框宿主) 出现: {conhost_count} 次", flush=True)
if conhost_count == 0:
    print(
        "[=] 结论：当前修复版 adb 带 CREATE_NO_WINDOW，仅捕获到 adb.exe 短时进程，"
        "无 conhost 黑框 -> 不再闪。闪窗的程序就是这些被轮询拉起的 adb.exe 子进程。",
        flush=True,
    )
else:
    print("[=] 结论：存在 conhost 黑框 -> 仍在闪。", flush=True)
