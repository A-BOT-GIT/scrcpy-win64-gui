"""PyInstaller 打包脚本：把 scrcpy GUI 打成单文件 scrcpy-gui.exe。

用法（在 scrcpy-gui 目录下）：
    python build_exe.py

产物：dist/scrcpy-gui.exe（双击即用，无需 Python）。
会把上级 scrcpy 发布包里的 exe/dll/server 一并打进 bundle，
运行时由 core/launcher.py 与 core/adb.py 从 sys._MEIPASS 找到它们。
"""
import os
import PyInstaller.__main__ as pyi

HERE = os.path.dirname(os.path.abspath(__file__))
SCRCPY_DIR = os.path.abspath(os.path.join(HERE, ".."))  # scrcpy-win64-v4.0
ENTRY = os.path.join(HERE, "main.py")

# 这些扩展名按二进制打进 bundle（保证 Windows 加载器能找到同目录依赖）
BINARY_EXT = {".exe", ".dll", ".server"}

binaries, datas = [], []
for name in os.listdir(SCRCPY_DIR):
    full = os.path.join(SCRCPY_DIR, name)
    if not os.path.isfile(full):
        continue
    ext = os.path.splitext(name)[1].lower()
    if ext in BINARY_EXT:
        binaries.append((full, "."))   # 解压到 MEIPASS 根，与 scrcpy.exe 同目录
    else:
        datas.append((full, "."))      # 其余资源（图片/脚本）一并携带

cmd = [
    ENTRY,
    "--onefile",
    "--windowed",        # 无控制台黑框，纯 GUI
    "--name", "scrcpy-gui",
    "--noconfirm",
    "--clean",
]
for src, dst in binaries:
    cmd += ["--add-binary", f"{src};{dst}"]
for src, dst in datas:
    cmd += ["--add-data", f"{src};{dst}"]

print(f"[build] binaries={len(binaries)} datas={len(datas)}")
pyi.run(cmd)
print("[build] done -> dist/scrcpy-gui.exe")
