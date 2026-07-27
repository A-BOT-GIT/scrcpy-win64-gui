"""pytest 全局配置（T3 验收修复）。

问题背景：
- T3 的 ``test_controller.py`` 构造 ``AppController`` 时会启动 ``QThread`` 子线程，
  并依赖跨线程 ``QueuedConnection`` 信号经 ``QSignalSpy.wait()`` 回传主线程。
  这**必须**有一个存活的 ``QCoreApplication`` 提供主线程事件循环，否则
  ``QSignalSpy.wait()`` 无法投递跨线程信号 → 用例超时 / pytest 挂死。
- ``test_connection_fsm.py`` 使用 ``qt_core_app`` fixture（此前未定义），
  缺 ``conftest`` 时这些用例在收集阶段即报 fixture 未找到。

本文件统一解决上述问题：
1. 在 import PyQt 之前设置 ``QT_QPA_PLATFORM=offscreen``（无显示器环境双保险）。
2. 提供 session 级 autouse 的 ``qt_core_app`` fixture，创建唯一
   ``QCoreApplication``；会话结束 ``quit()`` + 排空事件后销毁，确保进程干净退出。
"""
import os

# 必须在 import PyQt 之前设置，避免无显示器（CI / 无头）环境崩溃
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


import pytest


@pytest.fixture(scope="session", autouse=True)
def qt_core_app():
    """维持整个测试会话唯一的 ``QCoreApplication``。

    - 若已存在实例（如 pytest-qt 等）则复用，避免重复创建报错。
    - yield 给测试使用（``AppController`` / ``QSignalSpy`` 依赖它）。
    - teardown 时退出事件循环并排空剩余事件，防止挂起的跨线程事件 /
      子线程导致 pytest 进程不退出。
    """
    from PyQt6.QtCore import QCoreApplication

    app = QCoreApplication.instance()
    created = app is None
    if created:
        app = QCoreApplication([])

    yield app

    # 会话结束：退出循环 + 排空，确保跨线程排队信号被消费，进程可正常退出
    app.quit()
    app.processEvents()
