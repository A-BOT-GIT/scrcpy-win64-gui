"""诊断：当前系统里谁在反复拉起控制台窗口（黑框）。

- 排除本脚本自身进程树（bash / git / python / 本脚本的 conhost）
- 只监听系统里其余的 adb / scrcpy / conhost 进程
- 持续采样，累计“新出现的进程”即可暴露“反复闪现”的来源
- 对每个 conhost 打印其父进程名：父是 bash/explorer/cmd 属正常外壳；
  父是 python/scrcpy/scrcpy-gui 才是异常黑框
"""
import os
import sys
import time
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import psutil  # noqa: E402

MY_PID = os.getpid()
exclude = {MY_PID}
try:
    p = psutil.Process(MY_PID)
    while True:
        pp = p.ppid()
        if pp <= 0:
            break
        exclude.add(pp)
        p = psutil.Process(pp)
except Exception:
    pass


def name_of(pid):
    try:
        return psutil.Process(pid).name()
    except Exception:
        return "?"


seen = {}
lock = threading.Lock()
stop = threading.Event()


def scanner():
    known = set()
    while not stop.is_set():
        try:
            for pr in psutil.process_iter(
                ["pid", "ppid", "name", "exe", "cmdline", "create_time"]
            ):
                info = pr.info
                name = (info.get("name") or "").lower()
                cmd = " ".join(info.get("cmdline") or "")
                if not (
                    "adb" in name
                    or "adb" in cmd.lower()
                    or "conhost" in name
                    or "scrcpy" in name
                ):
                    continue
                pid = info["pid"]
                if pid in known:
                    continue
                pp = info.get("ppid")
                # 排除本脚本运行环境（bash/python/conhost 自身树）
                if pid in exclude or pp in exclude:
                    known.add(pid)
                    continue
                known.add(pid)
                with lock:
                    seen[pid] = {
                        "pid": pid,
                        "ppid": pp,
                        "pname": name_of(pp),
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

print("[*] 监听 12 秒，捕捉系统其余 scrcpy/adb/conhost 进程...", flush=True)
import core.adb as adb  # noqa: E402

for i in range(8):
    # 对照：修复版 adb 轮询是否会产生 conhost 黑框
    try:
        adb.list_devices()
    except Exception:
        pass
    time.sleep(1.4)

stop.set()
t.join(timeout=2)

with lock:
    rows = list(seen.values())

print(f"\n[+] 捕获（已排除本脚本环境）: {len(rows)} 个进程", flush=True)
adb_n = con_n = scr_n = 0
for r in sorted(rows, key=lambda x: x["t"] or 0):
    nm = (r["name"] or "").lower()
    if "adb" in nm or "adb" in r["cmd"].lower():
        adb_n += 1
    if "conhost" in nm:
        con_n += 1
    if "scrcpy" in nm:
        scr_n += 1
    flag = "  <-- 异常黑框?(父非外壳)" if ("conhost" in nm and r["pname"] not in ("bash.exe", "cmd.exe", "explorer.exe")) else ""
    print(f"  pid={r['pid']:>6} ppid={r['ppid']:>6}({r['pname']}) name={r['name']}{flag}", flush=True)
    print(f"         exe={r['exe']}", flush=True)
    print(f"         cmd={r['cmd']!r}", flush=True)

print(f"\n[=] adb*: {adb_n}  conhost: {con_n}  scrcpy*: {scr_n}", flush=True)
if con_n == 0:
    print("[=] 未发现来自非外壳父进程的 conhost 黑框。", flush=True)
else:
    print("[=] 存在 conhost 且其父不是 bash/cmd/explorer —— 即“闪窗”本体。", flush=True)
