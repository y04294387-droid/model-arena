"""一键打包 Windows 单文件 exe。

用法：
    python build_exe.py

产物：dist/ModelArena.exe（含应用图标）
"""
from __future__ import annotations

import PyInstaller.__main__

PyInstaller.__main__.run([
    "app/main.py",
    "--name=ModelArena",
    "--onefile",
    "--windowed",
    "--noconfirm",
    "--clean",
    "--paths=.",
    "--icon=app/icon.ico",
    "--add-data=app/icon.ico;app",
    "--hidden-import=app.core.store",
    "--hidden-import=app.core.api",
    "--hidden-import=app.core.scoring",
    "--hidden-import=app.core.analyzer",
    "--hidden-import=app.ui.main_window",
    "--hidden-import=app.ui.add_model_dialog",
    "--hidden-import=app.ui.widgets",
    "--hidden-import=app.ui.theme",
    "--exclude-module=tkinter",
])

print("\n打包完成：dist/ModelArena.exe")
