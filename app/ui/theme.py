"""简约白色 + 毛玻璃主题：圆角、柔和阴影、半透明质感。"""

ACCENT = "#3b82f6"          # 主蓝
ACCENT_SOFT = "#eff6ff"     # 浅蓝底
TEXT = "#1f2937"
MUTED = "#6b7280"
BORDER = "#e5e7eb"
BG = "#f8fafc"
GLASS = "rgba(255, 255, 255, 0.72)"

QSS = f"""
QWidget {{
    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
    font-size: 13px;
    color: {TEXT};
}}
QMainWindow, QDialog {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #f8fafc, stop:0.5 #eef2ff, stop:1 #fdf2f8);
}}

/* ---------- 按钮：大圆角 ---------- */
QPushButton {{
    background: rgba(255,255,255,0.85);
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 8px 18px;
    min-height: 20px;
    font-weight: 500;
}}
QPushButton:hover {{ background: {ACCENT_SOFT}; border-color: #c7d7f5; }}
QPushButton:pressed {{ background: #e0eaff; }}
QPushButton:disabled {{ color: #b0b8c4; background: #f1f3f6; }}
QPushButton#primary {{
    background: {ACCENT};
    color: white;
    border: 1px solid {ACCENT};
    border-radius: 12px;
    font-weight: 600;
}}
QPushButton#primary:hover {{ background: #2f6fe0; }}
QPushButton#primary:disabled {{ background: #a8c6f5; border-color: #a8c6f5; }}

/* ---------- 输入：圆角 + 聚焦高亮 ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser {{
    background: {GLASS};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 8px 12px;
    selection-background-color: #c9dcff;
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border: 2px solid {ACCENT}; }}
QTextBrowser {{ background: rgba(248,250,252,0.85); }}
QComboBox {{
    background: {GLASS}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 7px 12px; min-height: 18px;
}}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: white; border: 1px solid {BORDER}; border-radius: 10px;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT};
}}
QSpinBox, QDoubleSpinBox {{
    background: {GLASS}; border: 1px solid {BORDER}; border-radius: 12px; padding: 6px 10px;
}}

/* ---------- 列表 / 表格：圆角 ---------- */
QListWidget, QTableWidget, QTreeWidget {{
    background: {GLASS};
    border: 1px solid {BORDER};
    border-radius: 12px;
    alternate-background-color: rgba(248,250,252,0.9);
}}
QListWidget::item {{ padding: 9px 12px; border-bottom: 1px solid #f1f3f6; }}
QListWidget::item:selected {{ background: {ACCENT_SOFT}; color: {TEXT}; border-radius: 6px; }}
QListWidget::item:hover {{ background: rgba(239,246,255,0.8); }}
QHeaderView::section {{
    background: rgba(248,250,252,0.9); border: none; border-bottom: 1px solid {BORDER};
    padding: 9px; font-weight: 600; color: {MUTED};
}}
QTableWidget::item {{ padding: 4px 8px; }}

/* ---------- 卡片：毛玻璃 + 柔和阴影 ---------- */
QFrame#modelCard, QFrame#analysisPanel {{
    background: {GLASS};
    border: 1px solid rgba(229,231,235,0.9);
    border-radius: 16px;
}}
QFrame#card {{
    background: {GLASS};
    border: 1px solid {BORDER};
    border-radius: 14px;
}}

/* ---------- 标签 ---------- */
QLabel#title {{ font-size: 21px; font-weight: 700; }}
QLabel#section {{ font-size: 14px; font-weight: 600; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#error {{ color: #dc2626; }}
QLabel#success {{ color: #16a34a; }}
QLabel#modelName {{ font-weight: 700; font-size: 15px; }}
QLabel#metrics {{ color: {MUTED}; font-size: 12px; }}
QLabel#summary {{ font-weight: 600; font-size: 14px; }}

/* 状态徽标 */
QLabel#statusBadge {{
    border-radius: 9px; padding: 2px 10px; font-size: 11px; font-weight: 600;
    background: #f1f3f6; color: {MUTED};
}}
QLabel#statusBadge[kind="thinking"] {{ background: #fef3c7; color: #b45309; }}
QLabel#statusBadge[kind="streaming"] {{ background: {ACCENT_SOFT}; color: {ACCENT}; }}
QLabel#statusBadge[kind="done"] {{ background: #dcfce7; color: #15803d; }}
QLabel#statusBadge[kind="error"] {{ background: #fee2e2; color: #b91c1c; }}

/* 思考内容区 */
QPlainTextEdit#reasoning {{
    background: rgba(248,250,252,0.7);
    border: 1px dashed #d8dde5;
    border-radius: 10px;
    color: {MUTED};
    font-style: italic;
}}

/* 分析详情 */
QTextEdit#analysisDetail {{
    background: rgba(248,250,252,0.7);
    border-radius: 10px;
}}

/* ---------- 选项卡 / 菜单 / 滚动条 ---------- */
QTabWidget::pane {{ border: 1px solid {BORDER}; border-radius: 14px; top: -1px; background: {GLASS}; }}
QTabBar::tab {{
    background: transparent; border: none; border-bottom: none;
    padding: 10px 22px; margin-right: 4px; color: {MUTED};
    border-radius: 10px 10px 0 0;
}}
QTabBar::tab:selected {{ color: {ACCENT}; font-weight: 600; background: {GLASS}; }}
QTabBar::tab:hover {{ color: {TEXT}; background: rgba(239,246,255,0.6); }}
QStatusBar {{ background: rgba(248,250,252,0.8); border-top: 1px solid {BORDER}; }}
QMenuBar {{ background: transparent; border-bottom: 1px solid {BORDER}; }}
QMenuBar::item:selected, QMenu::item:selected {{ background: {ACCENT_SOFT}; border-radius: 6px; }}
QMenu {{ background: white; border: 1px solid {BORDER}; border-radius: 10px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #d3dae2; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #aab4be; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #d3dae2; border-radius: 5px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QToolTip {{ background: white; border: 1px solid {BORDER}; color: {TEXT}; padding: 5px 10px; border-radius: 6px; }}
QProgressBar {{
    background: rgba(241,243,246,0.8); border: 1px solid {BORDER}; border-radius: 10px;
    height: 12px; text-align: center; font-size: 11px; color: {MUTED};
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 10px; }}
QMessageBox {{ background: white; }}
"""
