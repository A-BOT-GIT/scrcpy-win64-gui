#!/usr/bin/env python
"""scrcpy-gui 真机配置遍历运行器（实际拉起 scrcpy，记录日志与报错）。

逐键逐选项生成 state -> core.launcher.build_args -> 实际 subprocess 拉起
scrcpy.exe（CREATE_NO_WINDOW，避免弹控制台），超时终止；
捕获合并的 stdout/stderr、退出码，判定结果并落盘：

  logs/<run_ts>/case_XXXX_<key>_<label>.log   每个配置一次 scrcpy 的完整输出
  logs/<run_ts>/summary.json                  结构化结果（供 CI / 二次分析）
  logs/<run_ts>/report.md                    人类可读报告（通过/报错/跳过）

判定：
  OK_LIVE  进程持续运行（投屏启动成功），由超时主动终止 -> 配置合法、设备已连
  OK        进程正常退出 rc=0
  ERROR     scrcpy 报错退出（rc!=0 且含错误关键词）-> 记录 scrcpy 原始错误行
  WARN      非零退出但无明确错误关键词
  SKIP_SAFE 关机/息屏等不安全项，不实际拉起，需人工验证

二进制与设备发现统一走 device_probe（与 pytest real_device 套件共用，单一事实来源），
配置表 (CONFIG_OPTIONS) 亦来自 device_probe，因此本运行器本身也是连接可用性的探测器。

用法:
  python tests/real_device/config_walker.py --serial R5GYC1RLKDP --timeout 3
  python tests/real_device/config_walker.py --only bitrate          # 只跑某键
  python tests/real_device/config_walker.py --scrcpy D:/x/scrcpy.exe
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.signals import STATE_DEFAULTS, STATE_KEYS  # noqa: E402
from core.launcher import build_args                # noqa: E402
from device_probe import (                          # noqa: E402
    find_adb, find_scrcpy, list_online_devices,
    CONFIG_OPTIONS as OPTIONS, SKIP_CONN_LOGIC, SKIP_SAFE,
)

CREATE_NO_WINDOW = 0x08000000

ERROR_KEYWORDS = [
    "error", "invalid", "unknown option", "failed", "assert", "exception",
    "cannot", "denied", "not found", "unable", "unrecognized",
]


def _first_wireless(devs):
    for d in devs:
        if ":" in d:
            return d
    return ""


def build_cases(only=None):
    cases = []
    for key in STATE_KEYS:
        if key in SKIP_CONN_LOGIC:
            continue
        if only and key != only:
            continue
        if key not in OPTIONS:
            continue
        for label, value in OPTIONS[key]:
            cases.append({"key": key, "label": label, "value": value})
    return cases


def _make_state(key, value, serial, wireless):
    """构造该 case 的完整 state。"""
    state = dict(STATE_DEFAULTS)
    if key in ("tcpip", "ip", "port"):
        # 无线相关：走 --tcpip，不挂 -s（build_args 自动处理）
        state["tcpip"] = True
        if wireless:
            ip, _, port = wireless.partition(":")
            state["ip"] = ip
            state["port"] = int(port) if port else 5555
        if key == "ip":
            state["ip"] = value
        elif key == "port":
            state["port"] = value
        state["device"] = ""
    else:
        state["device"] = serial
        if key == "recPath":
            state["record"] = True
            state["recPath"] = value  # 由调用方替换为临时路径
        elif key == "record":
            state["record"] = True
            state["recPath"] = "CONFIG_WALKER_REC_TMP"
            state["recFmt"] = "mp4"
        else:
            state[key] = value
    return state


def run_case(scrcpy, serial, wireless, case, timeout, rec_tmp):
    key, label, value = case["key"], case["label"], case["value"]
    state = _make_state(key, value, serial, wireless)
    # 录制临时文件路径
    if state.get("recPath") == "CONFIG_WALKER_REC_TMP":
        state["recPath"] = rec_tmp
    args = build_args(state)
    cmd = [scrcpy] + args

    t0 = time.time()
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1, creationflags=CREATE_NO_WINDOW,
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
        killed = False
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            out, _ = proc.communicate(timeout=2)
        except Exception:
            proc.kill()
            out, _ = proc.communicate()
        killed = True
        rc = proc.returncode if proc.returncode is not None else -9
    dt = time.time() - t0
    out = out or ""

    low = out.lower()
    if killed:
        status, note = "OK_LIVE", "进程持续运行（投屏启动成功），超时主动终止"
    elif rc != 0 and any(k in low for k in ERROR_KEYWORDS):
        errline = next((l.strip() for l in out.splitlines()
                        if any(k in l.lower() for k in ERROR_KEYWORDS)), "")
        status, note = "ERROR", f"scrcpy 报错退出 rc={rc}: {errline[:200]}"
    elif rc != 0:
        status, note = "WARN", f"非零退出 rc={rc}，未见明显错误关键词"
    else:
        status, note = "OK", "正常退出 rc=0"

    return {
        "key": key, "label": label, "value": repr(value),
        "cmd": " ".join(cmd), "status": status, "note": note,
        "rc": rc, "killed": killed, "duration_s": round(dt, 2),
        "log": out,
    }


def safe_filename(s):
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in s)


def main():
    ap = argparse.ArgumentParser(description="scrcpy 真机配置遍历运行器")
    ap.add_argument("--scrcpy", default=None, help="scrcpy.exe 路径（默认自动查找）")
    ap.add_argument("--adb", default=None, help="adb.exe 路径（默认自动查找）")
    ap.add_argument("--serial", default=None, help="USB 设备 serial（默认自动取首个）")
    ap.add_argument("--wireless", default=None, help="无线地址 ip:port（默认从 adb devices 解析）")
    ap.add_argument("--timeout", type=float, default=3.0, help="每 case 拉起超时秒数")
    ap.add_argument("--only", default=None, help="仅跑指定 state 键")
    ap.add_argument("--outdir", default=None, help="日志根目录")
    args = ap.parse_args()

    scrcpy = args.scrcpy or find_scrcpy()
    adb_exe = args.adb or find_adb()
    devs = list_online_devices()
    serial = args.serial or next((d for d in devs if ":" not in d), None) or ""
    wireless = args.wireless or _first_wireless(devs)
    outdir = args.outdir or os.path.join(os.path.dirname(__file__), "logs")
    run_ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(outdir, run_ts)
    os.makedirs(run_dir, exist_ok=True)

    print(f"[walker] scrcpy={scrcpy}")
    print(f"[walker] adb={adb_exe} devices={devs}")
    print(f"[walker] serial={serial!r} wireless={wireless!r} timeout={args.timeout}s")
    print(f"[walker] outdir={run_dir}")

    cases = build_cases(only=args.only)
    print(f"[walker] total cases={len(cases)}")

    results = []
    for i, case in enumerate(cases, 1):
        key = case["key"]
        if key in SKIP_SAFE:
            rec = {
                "key": key, "label": case["label"], "value": repr(case["value"]),
                "cmd": "(skipped - unsafe)", "status": "SKIP_SAFE",
                "note": "关闭设备电源/息屏，自动测试不安全，需人工验证",
                "rc": None, "killed": False, "duration_s": 0.0, "log": "",
            }
            results.append(rec)
            print(f"[{i}/{len(cases)}] {key}={case['label']:<10} SKIP_SAFE")
            continue

        rec_tmp = os.path.join(run_dir, f"rec_{i:03d}.mp4")
        rec = run_case(scrcpy, serial, wireless, case, args.timeout, rec_tmp)
        results.append(rec)
        # 写 per-case 日志
        fname = f"case_{i:03d}_{key}_{safe_filename(case['label'])}.log"
        with open(os.path.join(run_dir, fname), "w", encoding="utf-8") as f:
            f.write(f"# case {i}: {key}={case['label']} ({rec['value']})\n")
            f.write(f"# status={rec['status']} rc={rec['rc']} killed={rec['killed']} "
                     f"duration={rec['duration_s']}s\n")
            f.write(f"# cmd: {rec['cmd']}\n")
            f.write(f"# note: {rec['note']}\n")
            f.write("# ---- scrcpy output ----\n")
            f.write(rec["log"])
        print(f"[{i}/{len(cases)}] {key}={case['label']:<10} {rec['status']:<9} "
              f"rc={rec['rc']} {rec['note'][:60]}")
        # 设备释放间隔
        time.sleep(0.8)

    # summary.json
    with open(os.path.join(run_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({
            "scrcpy": scrcpy, "serial": serial, "wireless": wireless,
            "timeout": args.timeout, "run_ts": run_ts, "total": len(results),
            "results": results,
        }, f, ensure_ascii=False, indent=2)

    # report.md
    _write_report(os.path.join(run_dir, "report.md"), run_dir, scrcpy,
                  serial, wireless, args.timeout, results)

    # 汇总
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("\n[walker] === 汇总 ===")
    for k in ("OK_LIVE", "OK", "ERROR", "WARN", "SKIP_SAFE"):
        if k in counts:
            print(f"  {k:<10} {counts[k]}")
    print(f"  日志目录: {run_dir}")
    return results


def _write_report(path, run_dir, scrcpy, serial, wireless, timeout, results):
    lines = []
    lines.append("# scrcpy-gui 真机配置遍历报告\n")
    lines.append(f"- 时间: {datetime.datetime.now():%Y-%m-%d %H:%M:%S}")
    lines.append(f"- scrcpy: `{scrcpy}`")
    lines.append(f"- 设备(serial): `{serial}`  无线: `{wireless}`")
    lines.append(f"- 每 case 超时: {timeout}s  共 {len(results)} 项\n")

    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    lines.append("## 统计\n")
    for k in ("OK_LIVE", "OK", "ERROR", "WARN", "SKIP_SAFE"):
        if k in counts:
            lines.append(f"- **{k}**: {counts[k]}")
    lines.append("")

    lines.append("## 明细\n")
    lines.append("| # | 配置键 | 取值 | 状态 | rc | 说明 |")
    lines.append("|---|--------|------|------|----|------|")
    for i, r in enumerate(results, 1):
        lines.append(f"| {i} | `{r['key']}` | {r['label']} | {r['status']} | "
                     f"{r['rc']} | {r['note']} |")

    errs = [r for r in results if r["status"] in ("ERROR", "WARN")]
    if errs:
        lines.append("\n## 报错 / 告警汇总\n")
        for r in errs:
            lines.append(f"### `{r['key']}` = {r['label']}  ({r['status']})\n")
            lines.append(f"- 命令: `{r['cmd']}`")
            lines.append(f"- 说明: {r['note']}\n")

    lines.append("\n## 每 case 完整日志\n")
    for i, r in enumerate(results, 1):
        if r["status"] == "SKIP_SAFE":
            continue
        lines.append(f"- [{i}] `{r['key']}={r['label']}` -> "
                     f"`case_{i:03d}_{r['key']}_{r['label']}.log`")
    lines.append("")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    main()
