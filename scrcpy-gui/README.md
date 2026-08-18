# scrcpy-gui

`scrcpy-gui` 是面向 Windows 的 scrcpy 图形界面，用于管理设备连接、常用参数、预设和启动流程。

## 运行

在项目目录执行：

```powershell
python -m pip install -r requirements.txt
python main.py
```

GUI 会调用当前发行目录中的 scrcpy/ADB 工具。源码运行时请确保 `scrcpy.exe`、`adb.exe` 及其依赖位于可访问的发行目录或 PATH 中。

## 开发

离线测试：

```powershell
python -m pytest -q
```

需要 Android 设备的测试不会作为离线验收的一部分执行。设备测试前请确认 ADB 已连接，并单独检查连接、视频、音频和控制流程。

## 与 scrcpy 的关系

本项目提供 scrcpy 的 GUI 工作流和参数管理能力，不代表官方 scrcpy 项目。scrcpy 的核心代码、许可证、版权和来源信息保留在上层仓库中；请同时遵守 [Genymobile/scrcpy](https://github.com/Genymobile/scrcpy) 的许可证要求。

## 上游同步

本地 Git 保留 `upstream` 远端用于同步官方更新：

```powershell
git fetch upstream
git switch master
git merge upstream/master
git switch feature/scrcpy-gui
git merge master
```

每次同步后应运行离线测试，并在具备设备的环境中完成实际启动验证。
