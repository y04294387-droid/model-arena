"""可复用控件：模型回答卡片（含思考状态与实时指标）、自动分析结果面板。"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QSizePolicy,
    QTextEdit, QVBoxLayout, QWidget,
)


class ModelCard(QFrame):
    """模型回答卡片：顶部显示真实模型名称 + 实时指标，正文区显示思考/输出/错误。

    - 思考阶段：显示「思考中…」并流式展示思考内容（斜体、灰色）
    - 输出阶段：思考内容折叠/清空，只显示正文
    - 报错：明确显示错误信息
    """

    def __init__(self, model_name: str, parent=None):
        super().__init__(parent)
        self.setObjectName("modelCard")
        self.setMinimumWidth(340)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._model_name = model_name
        self._reasoning_shown = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        # 顶部：模型名称 + 状态徽标
        head = QHBoxLayout()
        head.setSpacing(8)
        self.name_label = QLabel(model_name)
        self.name_label.setObjectName("modelName")
        head.addWidget(self.name_label)
        self.status_badge = QLabel("等待中")
        self.status_badge.setObjectName("statusBadge")
        head.addWidget(self.status_badge)
        head.addStretch(1)
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("muted")
        head.addWidget(self.meta_label)
        lay.addLayout(head)

        # 实时指标条（每秒 token、首 token 延迟、总延迟）
        self.metrics_label = QLabel("")
        self.metrics_label.setObjectName("metrics")
        self.metrics_label.setWordWrap(True)
        lay.addWidget(self.metrics_label)

        # 思考内容区（可折叠，初始隐藏）
        self.reasoning_edit = QPlainTextEdit()
        self.reasoning_edit.setReadOnly(True)
        self.reasoning_edit.setPlaceholderText("思考中…")
        self.reasoning_edit.setObjectName("reasoning")
        self.reasoning_edit.setMaximumHeight(120)
        self.reasoning_edit.setVisible(False)
        lay.addWidget(self.reasoning_edit)

        # 正文输出区
        self.content = QPlainTextEdit()
        self.content.setReadOnly(True)
        self.content.setMinimumHeight(220)
        self.content.setPlaceholderText("等待输出…")
        lay.addWidget(self.content, 1)

    # ---- 状态 ----
    def set_status(self, text: str, kind: str = "idle"):
        """kind: idle / thinking / streaming / done / error"""
        self.status_badge.setText(text)
        self.status_badge.setProperty("kind", kind)
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

    def set_metrics(self, tokens_per_sec: float = 0.0, ttft_ms: int | None = None,
                    latency_ms: int | None = None, usage: dict | None = None):
        parts = []
        if tokens_per_sec:
            parts.append(f"⚡ {tokens_per_sec} tok/s")
        if ttft_ms is not None:
            parts.append(f"首字 {ttft_ms} ms")
        if latency_ms is not None:
            parts.append(f"总耗时 {latency_ms} ms")
        usage = usage or {}
        if usage.get("completion_tokens"):
            parts.append(f"{usage['completion_tokens']} tokens")
        self.metrics_label.setText(" · ".join(parts))

    # ---- 思考内容 ----
    def show_thinking(self):
        if not self._reasoning_shown:
            self._reasoning_shown = True
            self.reasoning_edit.setVisible(True)
            self.reasoning_edit.clear()
        self.set_status("思考中…", "thinking")

    def append_reasoning(self, text: str):
        self.show_thinking()
        self.reasoning_edit.insertPlainText(text)
        bar = self.reasoning_edit.verticalScrollBar()
        bar.setValue(bar.maximum())

    def finish_thinking(self):
        """思考完成：清空思考内容，只保留输出。"""
        self._reasoning_shown = False
        self.reasoning_edit.setVisible(False)
        self.reasoning_edit.clear()

    # ---- 正文 ----
    def append_text(self, text: str):
        self.set_status("输出中…", "streaming")
        self.content.insertPlainText(text)
        bar = self.content.verticalScrollBar()
        bar.setValue(bar.maximum())

    def set_error(self, message: str):
        self.set_status("调用失败", "error")
        self.finish_thinking()
        self.content.setPlainText(f"⚠️ 调用失败：\n{message}")

    def set_done(self):
        self.set_status("已完成", "done")
        self.finish_thinking()

    def set_meta(self, text: str):
        self.meta_label.setText(text)


class AnalysisPanel(QFrame):
    """自动分析结果面板：展示评委模型对每个回答的多维评分与结论。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("analysisPanel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        title = QLabel("🔍 自动分析结果")
        title.setObjectName("section")
        lay.addWidget(title)

        self.summary_label = QLabel("等待分析…")
        self.summary_label.setObjectName("summary")
        self.summary_label.setWordWrap(True)
        lay.addWidget(self.summary_label)

        self.detail_view = QTextEdit()
        self.detail_view.setReadOnly(True)
        self.detail_view.setObjectName("analysisDetail")
        lay.addWidget(self.detail_view, 1)

    def set_result(self, result: dict):
        winner = result.get("winner", "tie")
        summary = result.get("summary", "")
        if winner == "tie":
            self.summary_label.setText(f"🏳️ 结论：难分伯仲\n{summary}")
        else:
            self.summary_label.setText(f"🏆 结论：{winner} 胜出\n{summary}")

        lines = []
        for slot, m in result.items():
            if slot in ("winner", "summary") or not isinstance(m, dict):
                continue
            name = m.get("model_id") or slot
            dims = (f"严谨性 {m.get('rigor','-')} · 完美度 {m.get('quality','-')} · "
                    f"跑题度 {m.get('relevance','-')} · 权威性 {m.get('authority','-')}")
            lines.append(f"### {slot} · {name}\n{dims}")
            if m.get("tokens_per_sec"):
                lines.append(f"速率 {m['tokens_per_sec']} tok/s · 延迟 {m.get('latency_ms','-')} ms")
            weak = m.get("weaknesses") or []
            if weak:
                lines.append("**不足点：**\n" + "\n".join(f"- {w}" for w in weak))
            lines.append("")
        self.detail_view.setMarkdown("\n".join(lines))
