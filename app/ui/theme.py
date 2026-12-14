"""简约白色主题：接近原生桌面软件观感，无花哨渐变。"""

ACCENT = "#2f6fed"
TEXT = "#24292f"
MUTED = "#6e7781"
BORDER = "#d8dee4"
BG = "#f6f8fa"

QSS = f"""
QWidget {{
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QDialog {{ background: #ffffff; }}

/* ---------- 按钮 ---------- */
QPushButton {{
    background: #ffffff;
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 16px;
    min-height: 18px;
}}
QPushButton:hover {{ background: {BG}; border-color: #aab4be; }}
QPushButton:pressed {{ background: #eef1f4; }}
QPushButton:disabled {{ color: #9aa4af; background: {BG}; }}
QPushButton#primary {{
    background: {ACCENT};
    color: white;
    border: 1px solid {ACCENT};
    font-weight: 600;
}}
QPushButton#primary:hover {{ background: #2a63d4; }}
QPushButton#primary:disabled {{ background: #9db8f0; border-color: #9db8f0; }}
QPushButton#ghost {{ border: none; color: {ACCENT}; }}
QPushButton#ghost:hover {{ background: #eef3fd; }}

/* ---------- 输入 ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser {{
    background: #ffffff;
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 8px;
    selection-background-color: #c9dcff;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ACCENT}; }}
QTextBrowser {{ background: {BG}; }}
QComboBox {{
    background: #ffffff; border: 1px solid {BORDER}; border-radius: 6px;
    padding: 6px 10px; min-height: 18px;
}}
QComboBox QAbstractItemView {{
    background: white; border: 1px solid {BORDER};
    selection-background-color: #e7effd; selection-color: {TEXT};
}}
QSpinBox, QDoubleSpinBox {{
    background: white; border: 1px solid {BORDER}; border-radius: 6px; padding: 4px 8px;
}}

/* ---------- 列表 / 表格 ---------- */
QListWidget, QTableWidget, QTreeWidget {{
    background: #ffffff;
    border: 1px solid {BORDER};
    border-radius: 6px;
    alternate-background-color: {BG};
}}
QListWidget::item {{ padding: 8px 10px; border-bottom: 1px solid #eef1f4; }}
QListWidget::item:selected {{ background: #e7effd; color: {TEXT}; }}
QListWidget::item:hover {{ background: {BG}; }}
QHeaderView::section {{
    background: {BG}; border: none; border-bottom: 1px solid {BORDER};
    padding: 8px; font-weight: 600; color: {MUTED};
}}

/* ---------- 卡片 ---------- */
QFrame#card {{
    background: #ffffff;
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#aliasBadge {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 6px;
}}

/* ---------- 标签 ---------- */
QLabel#title {{ font-size: 20px; font-weight: 700; }}
QLabel#section {{ font-size: 14px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#error {{ color: #cf222e; }}
QLabel#success {{ color: #1a7f37; }}
QLabel#aliasText {{ font-weight: 700; font-size: 15px; }}

/* ---------- 星级 ---------- */
QToolButton#star {{ border: none; font-size: 20px; color: #d0d7de; }}
QToolButton#star:checked {{ color: #e3a008; }}

/* ---------- 选项卡 / 菜单 / 滚动条 ---------- */
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 6px; top: -1px; }}
QTabBar::tab {{
    background: #ffffff; border: 1px solid transparent; border-bottom: none;
    padding: 9px 20px; margin-right: 4px; color: {MUTED};
}}
QTabBar::tab:selected {{ color: {ACCENT}; font-weight: 600; border-bottom: 2px solid {ACCENT}; }}
QTabBar::tab:hover {{ color: {TEXT}; }}
QStatusBar {{ background: {BG}; border-top: 1px solid {BORDER}; }}
QMenuBar {{ background: #ffffff; border-bottom: 1px solid {BORDER}; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: #e7effd; }}
QMenu {{ background: white; border: 1px solid {BORDER}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #d0d7de; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #aab4be; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: white; border: 1px solid {BORDER}; color: {TEXT}; padding: 4px 8px; }}
QProgressBar {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 6px;
    height: 10px; text-align: center; font-size: 11px; color: {MUTED};
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 6px; }}
"""
