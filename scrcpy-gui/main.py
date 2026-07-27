"""scrcpy GUI 本地启动器入口。

运行：
    cd scrcpy-gui
    python main.py
（需先安装依赖：pip install -r requirements.txt）
"""
import sys

from PyQt6.QtWidgets import QApplication

from app.controller import AppController
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("scrcpy GUI")
    # T4 起：AppController 持有全部逻辑，MainWindow 仅作薄壳视图
    controller = AppController()
    win = MainWindow(controller)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
