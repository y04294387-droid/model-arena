"""添加模型弹窗（两步式）。

第一步：输入调用地址 + API Key → 点击「获取模型」
第二步：从接口返回的模型列表中选择一个 → 点击「添加」→ 添加成功
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QMessageBox, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from ..core import api


class _FetchThread(QThread):
    ok = Signal(list)
    fail = Signal(str)

    def __init__(self, base_url: str, api_key: str):
        super().__init__()
        self.base_url, self.api_key = base_url, api_key

    def run(self):
        try:
            self.ok.emit(api.fetch_models(self.base_url, self.api_key))
        except Exception as e:  # noqa: BLE001
            self.fail.emit(str(e))


class AddModelDialog(QDialog):
    """返回 self.base_url / self.model_id / self.api_key（accept 后有效）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加模型")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.base_url = ""
        self.model_id = ""
        self.api_key = ""
        self._thread: _FetchThread | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.addWidget(self._build_step1())
        self.stack.addWidget(self._build_step2())

    # ---------------- 第一步：密钥与调用地址 ----------------
    def _build_step1(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(14)

        title = QLabel("连接你的模型服务")
        title.setObjectName("section")
        lay.addWidget(title)
        hint = QLabel("支持任意 OpenAI 兼容接口（需能访问 <调用地址>/models）。")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)

        form = QFormLayout()
        form.setSpacing(10)
        self.base_url_edit = QLineEdit()
        self.base_url_edit.setPlaceholderText("调用地址，例如 https://api.deepseek.com/v1")
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setEchoMode(QLineEdit.Password)
        self.api_key_edit.setPlaceholderText("API Key（仅加密保存在本机）")
        form.addRow("调用地址", self.base_url_edit)
        form.addRow("API 密钥", self.api_key_edit)
        lay.addLayout(form)

        self.step1_status = QLabel("")
        self.step1_status.setWordWrap(True)
        lay.addWidget(self.step1_status)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        self.fetch_btn = QPushButton("获取模型")
        self.fetch_btn.setObjectName("primary")
        self.fetch_btn.clicked.connect(self._fetch)
        btns.addWidget(cancel)
        btns.addWidget(self.fetch_btn)
        lay.addLayout(btns)
        lay.addStretch(1)
        return page

    def _fetch(self):
        base_url = self.base_url_edit.text().strip()
        if not base_url:
            self._set_status("请先填写调用地址", error=True)
            return
        self.fetch_btn.setEnabled(False)
        self.fetch_btn.setText("正在获取…")
        self._set_status("正在请求模型列表，请稍候……")
        self._thread = _FetchThread(base_url, self.api_key_edit.text().strip())
        self._thread.ok.connect(self._on_models)
        self._thread.fail.connect(self._on_error)
        self._thread.start()

    def _set_status(self, text: str, error: bool = False):
        self.step1_status.setText(text)
        self.step1_status.setObjectName("error" if error else "muted")
        self.step1_status.style().unpolish(self.step1_status)
        self.step1_status.style().polish(self.step1_status)

    def _on_error(self, message: str):
        self.fetch_btn.setEnabled(True)
        self.fetch_btn.setText("获取模型")
        self._set_status(f"获取失败：{message}\n请检查调用地址、密钥与网络后重试。", error=True)

    def _on_models(self, ids: list[str]):
        self.fetch_btn.setEnabled(True)
        self.fetch_btn.setText("获取模型")
        self.base_url = self.base_url_edit.text().strip()
        self.api_key = self.api_key_edit.text().strip()
        self.model_list.clear()
        self._all_ids = ids
        self.model_list.addItems(ids)
        self.step2_hint.setText(f"已获取 {len(ids)} 个模型，请选择一个：")
        if ids:
            self.model_list.setCurrentRow(0)
        self.stack.setCurrentIndex(1)

    # ---------------- 第二步：选择模型并添加 ----------------
    def _build_step2(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setSpacing(12)

        self.step2_hint = QLabel("请选择一个模型")
        self.step2_hint.setObjectName("section")
        lay.addWidget(self.step2_hint)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索模型 ID……")
        lay.addWidget(self.search_edit)
        self._all_ids: list[str] = []

        self.model_list = QListWidget()
        self.model_list.setMinimumHeight(240)
        self.model_list.itemDoubleClicked.connect(lambda _: self._accept())
        lay.addWidget(self.model_list, 1)
        self.search_edit.textChanged.connect(self._filter)

        btns = QHBoxLayout()
        back = QPushButton("上一步")
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        btns.addWidget(back)
        btns.addStretch(1)
        self.add_btn = QPushButton("添加")
        self.add_btn.setObjectName("primary")
        self.add_btn.clicked.connect(self._accept)
        btns.addWidget(self.add_btn)
        lay.addLayout(btns)
        return page

    def _filter(self, text: str):
        self.model_list.clear()
        matches = [i for i in self._all_ids if text.lower() in i.lower()]
        self.model_list.addItems(matches)
        if matches:
            self.model_list.setCurrentRow(0)

    def _accept(self):
        item = self.model_list.currentItem()
        if item is None:
            QMessageBox.information(self, "提示", "请先在列表中选择一个模型")
            return
        self.model_id = item.text()
        self.accept()
