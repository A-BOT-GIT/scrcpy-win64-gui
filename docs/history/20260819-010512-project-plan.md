# scrcpy-gui 工作流规范化计划

## 项目目标与预期结果

在现有 `D:\scrcpy-win64-v4.0\scrcpy-gui` 目录内，将 GUI 作为当前活动项目规范化，不创建第二份源码副本、不改写现有 Git 历史，并保留与官方 scrcpy 的同步能力。项目名称统一使用 `scrcpy-gui`，同时保留 scrcpy 的许可证、版权和来源说明。

## 当前项目状态

- Git 根目录为 `D:\scrcpy-win64-v4.0`，`origin` 指向个人 GitHub 仓库，`upstream` 指向 `Genymobile/scrcpy`。
- 工作区存在 GUI 重构、旧 `scrcpy-gui-v2` 清理和运行产物等未提交变更。
- 活动源码目录是 `scrcpy-gui`；本次不恢复旧目录、不重置用户修改。

## 实现变更

- 创建工作区保护分支，保留当前未提交状态。
- 更新 GUI 项目 README、应用标识和运行说明，统一使用 `scrcpy-gui`，避免宣称官方归属。
- 在项目级 `.gitignore` 中忽略构建物、运行时数据、截图、视频和 Python 缓存；保留源码、测试和必要文档。
- 将明确属于当前 GUI 的源码、测试、文档和配置整理为一次基线提交，并创建 `feature/scrcpy-gui` 开发分支。
- 保留 `origin` 与 `upstream` 远端，不删除 fork 关系，不执行远端推送。

## 接口、配置与行为

- GUI 运行入口仍为 `scrcpy-gui/main.py`，应用显示名为 `scrcpy-gui`。
- PyQt6、pytest 依赖和现有命令构建、设备连接、预设及主题行为保持不变。
- 后续上游同步使用 `git fetch upstream`，先更新稳定分支，再合并到 GUI 开发分支。

## 边界与失败处理

- 不删除或重置当前工作区文件；无法确认归属的文件先保留在保护分支和工作区中。
- 不纳入 EXE、DLL、视频、截图、缓存和临时目录的基线提交。
- 真实设备测试依赖当前机器的 Android/ADB 环境，无法具备时只执行离线测试和启动检查。

## 测试与验收

- 执行 GUI 离线 pytest、入口导入/编译检查。
- 验证 Git 状态、保护分支、基线提交和 `feature/scrcpy-gui` 分支。
- 验收：工作区修改未丢失，GUI 名称统一，许可证/来源保留，项目可运行，后续可按 upstream 流程同步。

## 假设与排除项

- 基线采用当前工作区快照，不迁移或重写历史。
- 不创建 `D:\scrcpy-gui`，不新建 GitHub 仓库，不推送远端。
- 不修改根目录官方 scrcpy 核心源码的功能行为。
