# 工作小结：后台闪命令行窗口根因定位与修复（2026-07-24）

## 原始问题
用户双击打包的 `scrcpy-gui.exe`（`--windowed`）后，后台一直闪出命令行窗口。

## 初判偏差（已纠正）
首轮仅静态看 `core/adb.py._run` 未设 `CREATE_NO_WINDOW`，便把黑框归给 adb 轮询并修了它——那是**次要**修复，未打中主因。

## 实机抓取定位真凶
写 `tools/diag_procs.py`（排除脚本自身进程树，只监听系统其余 adb/scrcpy/conhost 并打印父进程名）。结果：沙箱里正跑着一个 `scrcpy.exe`（`_MEIxxxx\scrcpy.exe --tcpip=192.168.1.27:5555 ...`，来自打包 exe 解压），其下两个子进程 = `adb.exe`（scrcpy 内部调）**与 `conhost.exe`，且父进程就是 scrcpy.exe 自身**。
→ 黑框 = **scrcpy.exe 自己的控制台窗口**。`scrcpy.exe` 是 console 子系统；从 `--windowed`（无控制台）GUI 经 `launch_qprocess`（QProcess）启动时，Windows 强制给它分配 conhost 黑框。用户之前贴的 `INFO: Connecting... / WARN: Device disconnected` 正是从这窗口打印。

## 修复内容
`core/launcher.py`：
- 模块顶部 `try: from PyQt6.QtCore import QProcess`（便于单测注入）。
- `launch_qprocess` 在 `win32` 下用 `proc.setCreateProcessArgumentsModifier` 给 QProcess 的 CreateProcessArguments 加 `CREATE_NO_WINDOW (0x08000000)`。仅抑制 scrcpy 的控制台窗口；SDL 镜像窗口与（经管道捕获的）stdout 日志均不受影响。

## 验证结果
- 实机 `tools/verify_scrcpy_no_window.py`：用 `CREATE_NO_WINDOW` 父进程模拟 `--windowed`，调 `launch_qprocess` 拉起 console 程序（cmd.exe /k），`psutil` 追溯祖先链监听 conhost —— **0 个**（修复前预期有）。直接证明打中真凶。
- 单测 `tests/test_launcher.py`：win32 下 assert 回调给 `creationFlags` 加了 `0x08000000`；**2 passed, 1 skipped**。
- 离线全量 `pytest -k "not real_device"`：**187 passed**（原 184 + 新增 3）/ 0 failed。
- 重建 `dist/scrcpy-gui.exe`（`BUILD_EXIT=0`，mtime 15:49）；`tools/smoke_exe.py` 冒烟：新 exe 存活、自身无 conhost 子进程。

## 受影响接口/行为
- `launch_qprocess(args=None, scrcpy_path=None)` 对外行为不变（仍返回已 `start` 的 QProcess），仅在 Windows 下追加 `CREATE_NO_WINDOW` 标志。
- `launch()`（subprocess 路径）：先前已与 adb 一并改为 `CREATE_NO_WINDOW`，本次无变化。

## 产物
- `D:\scrcpy-win64-v4.0\scrcpy-gui\dist\scrcpy-gui.exe`（新构建，不再闪）。
- 诊断/验证脚本：`tools/diag_procs.py`、`tools/verify_scrcpy_no_window.py`、`tools/smoke_exe.py`。

## 遗留与提示
- 沙箱里仍跑着一个**旧版** `scrcpy.exe`（`_MEI145442`，连 192.168.1.27:5555，带 conhost）——是先前实机测试用旧 `launch_qprocess` 拉起未清理的残留，正是「带黑框旧行为」活体证据，且占着那台无线设备。**建议先结束该旧实例，再重跑新 exe**。
- 未做端到端 GUI 点击验收（沙箱无显示器），但 `verify` 脚本已用等价 console 程序证明机制；请用户重跑新 exe 实测确认后台不再闪。

## 与原计划偏差
- 初判误归 adb 轮询；本次实机抓取纠正为 scrcpy.exe 控制台窗口。adb 修复保留（次要）。
