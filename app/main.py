"""Model Arena 桌面版入口。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.ui.main_window import MainWindow
from app.ui.theme import QSS


def _resource_path(name: str) -> str:
    """兼容 PyInstaller 打包后的资源路径。"""
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return str(Path(base) / name)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Model Arena")
    app.setOrganizationName("ModelArena")
    app.setStyleSheet(QSS)
    # 应用图标（窗口 + 任务栏）
    icon_path = _resource_path("icon.ico")
    if Path(icon_path).exists():
        app.setWindowIcon(QIcon(icon_path))
    window = MainWindow()
    window.show()
    if os.environ.get("MODEL_ARENA_SMOKE") == "1":
        # 打包自检：启动后立即退出，用于验证 exe 可用
        from PySide6.QtCore import QTimer
        QTimer.singleShot(3000, app.quit)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
