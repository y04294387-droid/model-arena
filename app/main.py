"""Model Arena 桌面版入口。"""
from __future__ import annotations

import os
import sys

from PySide6.QtWidgets import QApplication

from app.ui.main_window import MainWindow
from app.ui.theme import QSS


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Model Arena")
    app.setOrganizationName("ModelArena")
    app.setStyleSheet(QSS)
    window = MainWindow()
    window.show()
    if os.environ.get("MODEL_ARENA_SMOKE") == "1":
        # 打包自检：启动后立即退出，用于验证 exe 可用
        from PySide6.QtCore import QTimer
        QTimer.singleShot(3000, app.quit)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
