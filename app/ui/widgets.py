"""可复用控件：星级评分、多维评分面板、匿名模型卡片。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..core.scoring import DIMENSIONS, QUICK_TAGS, weighted_score


class StarRating(QWidget):
    """1-5 星评分控件。"""
    valueChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._value = 0
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        self.stars: list[QToolButton] = []
        for i in range(1, 6):
            s = QToolButton()
            s.setObjectName("star")
            s.setText("★")
            s.setCheckable(True)
            s.setCursor(Qt.PointingHandCursor)
            s.clicked.connect(lambda _=False, v=i: self.setValue(v))
            lay.addWidget(s)
            self.stars.append(s)
        lay.addStretch(1)

    def setValue(self, value: int):
        self._value = value
        for i, s in enumerate(self.stars, start=1):
            s.setChecked(i <= value)
        self.valueChanged.emit(value)

    def value(self) -> int:
        return self._value


class RatingPanel(QFrame):
    """多维评分面板：4 个维度 + 加权总分 + 快捷标签 + 文字评价 + 置信度 + 最佳标记。

    相比单一打分，这里的改进点：
    - 维度拆解避免"凭感觉给一个总分"
    - 加权总分实时可见，权重透明
    - 快捷标签让低分原因可统计（幻觉 / 跑题 / 冗余……）
    - 置信度让后续分析可以过滤掉"没把握"的评分
    """
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 12)
        lay.setSpacing(8)

        self.dim_stars: dict[str, StarRating] = {}
        grid = QGridLayout()
        grid.setSpacing(6)
        for row, (key, name, tooltip) in enumerate(DIMENSIONS):
            label = QLabel(name)
            label.setToolTip(tooltip)
            stars = StarRating()
            stars.setToolTip(tooltip)
            stars.valueChanged.connect(self._update_weighted)
            grid.addWidget(label, row, 0)
            grid.addWidget(stars, row, 1)
            self.dim_stars[key] = stars
        self.weighted_label = QLabel("加权总分 —")
        self.weighted_label.setObjectName("muted")
        grid.addWidget(self.weighted_label, len(DIMENSIONS), 0, 1, 2)
        lay.addLayout(grid)

        # 快捷标签
        tag_row = QHBoxLayout()
        tag_row.setSpacing(6)
        self.tag_buttons: list[QPushButton] = []
        for tag in QUICK_TAGS[:4]:
            b = QPushButton(tag)
            b.setCheckable(True)
            tag_row.addWidget(b)
            self.tag_buttons.append(b)
        lay.addLayout(tag_row)
        tag_row2 = QHBoxLayout()
        tag_row2.setSpacing(6)
        for tag in QUICK_TAGS[4:]:
            b = QPushButton(tag)
            b.setCheckable(True)
            tag_row2.addWidget(b)
            self.tag_buttons.append(b)
        lay.addLayout(tag_row2)

        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText("文字评价：回答质量、是否跑题、亮点与问题……")
        self.note_edit.setMaximumHeight(64)
        lay.addWidget(self.note_edit)

        bottom = QHBoxLayout()
        self.winner_check = QCheckBox("本场最佳")
        bottom.addWidget(self.winner_check)
        bottom.addWidget(QLabel("置信度"))
        self.confidence_combo = QComboBox()
        self.confidence_combo.addItems(["1 没把握", "2", "3 一般", "4", "5 很确定"])
        self.confidence_combo.setCurrentIndex(2)
        bottom.addWidget(self.confidence_combo)
        bottom.addStretch(1)
        lay.addLayout(bottom)

    def _update_weighted(self):
        dims = self.dimensions()
        if any(dims.values()):
            self.weighted_label.setText(f"加权总分 {weighted_score(dims):.2f}")
        else:
            self.weighted_label.setText("加权总分 —")

    def dimensions(self) -> dict:
        return {k: s.value() for k, s in self.dim_stars.items()}

    def tags(self) -> list[str]:
        return [b.text() for b in self.tag_buttons if b.isChecked()]

    def has_input(self) -> bool:
        return (any(self.dimensions().values()) or self.winner_check.isChecked()
                or bool(self.tags()) or bool(self.note_edit.toPlainText().strip()))

    def to_rating(self) -> dict:
        return {
            "dims": self.dimensions(),
            "is_winner": self.winner_check.isChecked(),
            "tags": self.tags(),
            "note": self.note_edit.toPlainText().strip(),
            "confidence": self.confidence_combo.currentIndex() + 1,
        }


class ModelCard(QFrame):
    """匿名模型卡片：只显示代号，不显示真实名称。"""
    def __init__(self, alias: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumWidth(300)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        head = QHBoxLayout()
        self.alias_label = QLabel(alias)
        self.alias_label.setObjectName("aliasText")
        head.addWidget(self.alias_label)
        head.addStretch(1)
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("muted")
        head.addWidget(self.meta_label)
        lay.addLayout(head)

        self.content = QPlainTextEdit()
        self.content.setReadOnly(True)
        self.content.setMinimumHeight(200)
        lay.addWidget(self.content, 1)

    def append_text(self, text: str):
        self.content.insertPlainText(text)
        bar = self.content.verticalScrollBar()
        bar.setValue(bar.maximum())

    def set_meta(self, text: str):
        self.meta_label.setText(text)

    def reveal(self, model_id: str):
        self.alias_label.setText(f"{self.alias_label.text()} · {model_id}")
