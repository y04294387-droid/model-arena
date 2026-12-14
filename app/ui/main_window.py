"""Model Arena 桌面版主窗口：对战 / 历史 / 排行与分析 / 设置。

重构要点：
- 无匿名：直接显示模型真实名称
- 思考状态：思考中流式显示思考内容，完成后清空只留正文
- 错误提示：两个对话框各自显示返回内容，报错明确提示
- 自动分析：两边跑完后软件自动评测，无需用户手动评分
- 实时指标：每秒 token 速率、首字延迟、总耗时
"""
from __future__ import annotations

import queue
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QTabWidget, QTableWidget, QTableWidgetItem, QTextBrowser, QVBoxLayout, QWidget,
)

from ..core import api, analyzer, scoring, store
from .add_model_dialog import AddModelDialog
from .widgets import AnalysisPanel, ModelCard


# ---------------------------------------------------------------- 对战线程
class BattleThread(QThread):
    """并发调用多个模型，流式回传思考/正文/完成/错误事件。"""
    reasoning = Signal(int, str)       # model_pk, text（思考增量）
    delta = Signal(int, str)           # model_pk, text（正文增量）
    model_done = Signal(int, dict)     # model_pk, meta
    model_error = Signal(int, str)     # model_pk, error
    completed = Signal(int)            # battle_id

    def __init__(self, models: list[dict], prompt: str, system_prompt: str,
                 temperature: float):
        super().__init__()
        self.models, self.prompt, self.system_prompt = models, prompt, system_prompt
        self.temperature = temperature

    def run(self):
        battle_id = store.create_battle(
            self.prompt, self.system_prompt, self.temperature, False,
        )
        messages = ([{"role": "system", "content": self.system_prompt}] if self.system_prompt.strip() else []) + [
            {"role": "user", "content": self.prompt}
        ]
        events: queue.Queue = queue.Queue()

        def worker(position: int, m: dict):
            key = store.get_model_key(m["id"])
            parts: list[str] = []
            reasoning_parts: list[str] = []
            final: dict = {}
            for ev in api.stream_chat(m["base_url"], key, m["model_id"], messages, self.temperature):
                if ev["type"] == "reasoning":
                    reasoning_parts.append(ev["text"])
                    events.put(("reasoning", m["id"], ev["text"]))
                elif ev["type"] == "delta":
                    parts.append(ev["text"])
                    events.put(("delta", m["id"], ev["text"]))
                else:
                    final = ev
            usage = final.get("usage") or {}
            cost = api.estimate_cost(m.get("price_in", 0), m.get("price_out", 0), usage)
            slot = chr(ord("A") + position)  # 短代号 A/B/C，仅用于分析标识，不对用户显示
            resp_id = store.save_response(
                battle_id, m["id"], slot, position, "".join(parts),
                final.get("latency_ms"), usage, final.get("error"), cost,
                reasoning_content="".join(reasoning_parts),
                ttft_ms=final.get("ttft_ms"),
                tokens_per_sec=final.get("tokens_per_sec", 0.0),
                reasoning_tokens_per_sec=final.get("reasoning_tokens_per_sec", 0.0),
            )
            meta = {"latency_ms": final.get("latency_ms"), "ttft_ms": final.get("ttft_ms"),
                    "usage": usage, "cost": cost, "response_id": resp_id,
                    "tokens_per_sec": final.get("tokens_per_sec", 0.0)}
            events.put(("error" if final.get("error") else "done", m["id"],
                        final.get("error") or meta))

        with ThreadPoolExecutor(max_workers=max(1, len(self.models))) as pool:
            futures = [pool.submit(worker, pos, m) for pos, m in enumerate(self.models)]
            finished = 0
            while finished < len(futures):
                kind, pk, payload = events.get()
                if kind == "reasoning":
                    self.reasoning.emit(pk, payload)
                elif kind == "delta":
                    self.delta.emit(pk, payload)
                elif kind == "done":
                    self.model_done.emit(pk, payload)
                    finished += 1
                else:
                    self.model_error.emit(pk, payload)
                    finished += 1
            for f in futures:
                f.result()
        self.completed.emit(battle_id)


# ---------------------------------------------------------------- 自动分析线程
class AnalyzeThread(QThread):
    """对战结束后自动分析（评委模型打分），全程无需用户操作。"""
    finished_analysis = Signal(dict)

    def __init__(self, battle_id: int, entries: list[dict], judge: dict | None, judge_key: str):
        super().__init__()
        self.battle_id, self.entries, self.judge, self.judge_key = battle_id, entries, judge, judge_key

    def run(self):
        result = analyzer.analyze_battle(self.battle_id, self.entries, self.judge, self.judge_key)
        self.finished_analysis.emit(result)


# ---------------------------------------------------------------- 主窗口
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        store.init_db()
        self.setWindowTitle("Model Arena · 多模型自动评测")
        self.resize(1360, 900)

        self.cards: dict[int, ModelCard] = {}
        self.current_battle_id: int | None = None
        self.battle_thread: BattleThread | None = None
        self.analyze_thread: AnalyzeThread | None = None
        self.model_meta: dict[int, dict] = {}   # model_pk -> {base_url, model_id, api_key}

        self._build_menu()
        tabs = QTabWidget()
        tabs.addTab(self._build_battle_tab(), "对战")
        tabs.addTab(self._build_history_tab(), "历史")
        tabs.addTab(self._build_analysis_tab(), "自动评测榜")
        tabs.addTab(self._build_settings_tab(), "设置")
        self.setCentralWidget(tabs)
        self.tabs = tabs
        self.statusBar().showMessage("就绪 · 对战结束后自动分析，无需手动评分")
        self._reload_models()

    # ---------------- 菜单 ----------------
    def _build_menu(self):
        file_menu = self.menuBar().addMenu("文件")
        for text, fmt in [("导出数据集 JSON", "json"), ("导出数据集 CSV", "csv")]:
            act = QAction(text, self)
            act.triggered.connect(lambda _=False, f=fmt: self._export(f))
            file_menu.addAction(act)
        report_act = QAction("生成评测报告 (Markdown)", self)
        report_act.triggered.connect(self._export_report)
        file_menu.addAction(report_act)
        file_menu.addSeparator()
        quit_act = QAction("退出", self)
        quit_act.triggered.connect(self.close)
        file_menu.addAction(quit_act)

        help_menu = self.menuBar().addMenu("帮助")
        about = QAction("关于", self)
        about.triggered.connect(lambda: QMessageBox.about(
            self, "关于 Model Arena",
            "Model Arena 桌面版 v1.0\n\n多模型自动对比评测 · 全程自动分析\n"
            "所有数据保存在本机，API Key 加密存储。"))
        help_menu.addAction(about)

    # ---------------- 对战页 ----------------
    def _build_battle_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        # 模型区：直接显示真实名称
        model_head = QHBoxLayout()
        model_head.addWidget(self._section("参战模型"))
        model_head.addStretch(1)
        self.add_model_btn = QPushButton("＋ 添加模型")
        self.add_model_btn.setObjectName("primary")
        self.add_model_btn.clicked.connect(self._open_add_model)
        self.remove_model_btn = QPushButton("移除选中")
        self.remove_model_btn.clicked.connect(self._remove_selected_model)
        model_head.addWidget(self.add_model_btn)
        model_head.addWidget(self.remove_model_btn)
        lay.addLayout(model_head)

        self.model_list = QListWidget()
        self.model_list.setMaximumHeight(120)
        self.model_list.setSelectionMode(QListWidget.ExtendedSelection)
        lay.addWidget(self.model_list)

        lay.addWidget(self._section("Prompt"))
        self.prompt_edit = QPlainTextEdit()
        self.prompt_edit.setPlaceholderText("输入要同时问所有参战模型的问题……")
        self.prompt_edit.setMaximumHeight(90)
        lay.addWidget(self.prompt_edit)
        self.system_edit = QLineEdit()
        self.system_edit.setPlaceholderText("System Prompt（可选）")
        lay.addWidget(self.system_edit)

        opts = QHBoxLayout()
        opts.addWidget(QLabel("Temperature"))
        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0, 2)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(0.7)
        opts.addWidget(self.temp_spin)
        opts.addWidget(QLabel("评委模型（自动分析用）"))
        self.judge_combo = QComboBox()
        self.judge_combo.addItem("自动选择（第一个参战模型）", None)
        opts.addWidget(self.judge_combo, 1)
        self.run_btn = QPushButton("开始对战")
        self.run_btn.setObjectName("primary")
        self.run_btn.clicked.connect(self._run_battle)
        opts.addWidget(self.run_btn)
        lay.addLayout(opts)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        self.progress.setRange(0, 0)  # 忙碌指示
        lay.addWidget(self.progress)

        # 结果区：模型卡片（并排）
        self.result_area = QScrollArea()
        self.result_area.setWidgetResizable(True)
        self.result_container = QWidget()
        self.result_layout = QHBoxLayout(self.result_container)
        self.result_layout.setSpacing(14)
        self.result_area.setWidget(self.result_container)
        lay.addWidget(self.result_area, 1)

        # 自动分析结果面板
        self.analysis_panel = AnalysisPanel()
        self.analysis_panel.setVisible(False)
        lay.addWidget(self.analysis_panel)

        return page

    def _section(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("section")
        return l

    # ---------------- 模型管理 ----------------
    def _reload_models(self):
        self.model_list.clear()
        models = store.list_models()
        for m in models:
            item = QListWidgetItem(m["model_id"])
            item.setData(Qt.UserRole, m["id"])
            item.setToolTip(f"{m['base_url']}")
            self.model_list.addItem(item)
        if not models:
            item = QListWidgetItem("尚未添加模型，点击右上角「＋ 添加模型」开始")
            item.setFlags(Qt.NoItemFlags)
            self.model_list.addItem(item)

        # 刷新评委模型下拉
        current = self.judge_combo.currentData()
        self.judge_combo.clear()
        self.judge_combo.addItem("自动选择（第一个参战模型）", None)
        for m in models:
            self.judge_combo.addItem(m["model_id"], m["id"])
        if current is not None:
            idx = self.judge_combo.findData(current)
            if idx >= 0:
                self.judge_combo.setCurrentIndex(idx)

    def _open_add_model(self):
        dlg = AddModelDialog(self)
        if dlg.exec() == QDialog.Accepted:
            store.add_model(dlg.base_url, dlg.model_id, dlg.api_key)
            self._reload_models()
            self.statusBar().showMessage(f"添加成功：{dlg.model_id}", 6000)
            QMessageBox.information(self, "添加成功",
                                    f"模型已添加成功。\n\n模型：{dlg.model_id}\n调用地址：{dlg.base_url}")

    def _remove_selected_model(self):
        removed = False
        for item in self.model_list.selectedItems():
            pk = item.data(Qt.UserRole)
            if pk:
                store.remove_model(pk)
                removed = True
        if removed:
            self._reload_models()
            self.statusBar().showMessage("已移除选中模型", 4000)

    def _selected_models(self) -> list[dict]:
        models = {m["id"]: m for m in store.list_models()}
        selected = []
        for i in range(self.model_list.count()):
            item = self.model_list.item(i)
            pk = item.data(Qt.UserRole)
            if pk and (item.isSelected() or self.model_list.count() == 1):
                selected.append(models[pk])
        if not selected:
            selected = list(models.values())
        return selected

    # ---------------- 对战 ----------------
    def _clear_results(self):
        while self.result_layout.count():
            w = self.result_layout.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.cards = {}
        self.analysis_panel.setVisible(False)

    def _run_battle(self):
        prompt = self.prompt_edit.toPlainText().strip()
        models = self._selected_models()
        if not prompt:
            QMessageBox.information(self, "提示", "请先输入 Prompt")
            return
        if not models:
            QMessageBox.information(self, "提示", "请先添加模型")
            return
        self._clear_results()
        self.model_meta = {m["id"]: {"base_url": m["base_url"], "model_id": m["model_id"],
                                     "api_key": store.get_model_key(m["id"])} for m in models}
        for m in models:
            card = ModelCard(m["model_id"])
            self.result_layout.addWidget(card)
            self.cards[m["id"]] = card

        self.run_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.battle_thread = BattleThread(
            models, prompt, self.system_edit.text(), self.temp_spin.value(),
        )
        t = self.battle_thread
        t.reasoning.connect(self._on_reasoning)
        t.delta.connect(self._on_delta)
        t.model_done.connect(self._on_model_done)
        t.model_error.connect(self._on_model_error)
        t.completed.connect(self._on_battle_complete)
        t.start()
        self.statusBar().showMessage("对战进行中…", 0)

    def _on_reasoning(self, pk: int, text: str):
        if pk in self.cards:
            self.cards[pk].append_reasoning(text)

    def _on_delta(self, pk: int, text: str):
        if pk in self.cards:
            self.cards[pk].append_text(text)

    def _on_model_done(self, pk: int, meta: dict):
        if pk not in self.cards:
            return
        card = self.cards[pk]
        card.set_done()
        card.set_metrics(
            tokens_per_sec=meta.get("tokens_per_sec", 0.0),
            ttft_ms=meta.get("ttft_ms"),
            latency_ms=meta.get("latency_ms"),
            usage=meta.get("usage"),
        )
        if meta.get("cost"):
            card.set_meta(f"¥{meta['cost']:.4f}")

    def _on_model_error(self, pk: int, err: str):
        if pk in self.cards:
            self.cards[pk].set_error(err)

    def _on_battle_complete(self, battle_id: int):
        self.current_battle_id = battle_id
        self.run_btn.setEnabled(True)
        self.progress.setVisible(False)
        self.statusBar().showMessage(f"对战 #{battle_id} 完成，正在自动分析…", 0)

        # 组装自动分析输入
        entries = []
        detail = store.get_responses(battle_id)
        for idx, (pk, meta) in enumerate(self.model_meta.items()):
            card = self.cards.get(pk)
            content = card.content.toPlainText() if card else ""
            r = next((x for x in detail if x["model_pk"] == pk), None)
            slot = chr(ord("A") + idx)
            entries.append({
                "slot": slot,
                "model_id": meta["model_id"],
                "content": content,
                "latency_ms": r["latency_ms"] if r else None,
                "tokens_per_sec": r["tokens_per_sec"] if r else 0.0,
                "ttft_ms": r["ttft_ms"] if r else None,
                "base_url": meta["base_url"],
                "api_key": meta["api_key"],
            })

        # 评委模型选择
        judge = None
        judge_key = ""
        judge_pk = self.judge_combo.currentData()
        if judge_pk is not None:
            models = {m["id"]: m for m in store.list_models()}
            if judge_pk in models:
                jm = models[judge_pk]
                judge = {"model_id": jm["model_id"], "base_url": jm["base_url"]}
                judge_key = store.get_model_key(jm["id"])

        self.analysis_panel.setVisible(True)
        self.analysis_panel.set_result({"winner": "tie", "summary": "正在自动分析，请稍候…", "_placeholder": True})
        self.analyze_thread = AnalyzeThread(battle_id, entries, judge, judge_key)
        self.analyze_thread.finished_analysis.connect(self._on_analysis_done)
        self.analyze_thread.start()

    def _on_analysis_done(self, result: dict):
        result.pop("_placeholder", None)
        self.analysis_panel.set_result(result)
        self.statusBar().showMessage("自动分析完成", 8000)
        self._load_analysis()

    # ---------------- 历史页 ----------------
    def _build_history_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 20, 20, 20)
        top = QHBoxLayout()
        top.addWidget(QLabel("搜索"))
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("按 Prompt 关键字筛选……")
        self.history_search.textChanged.connect(self._load_history)
        top.addWidget(self.history_search, 1)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self._load_history)
        top.addWidget(refresh)
        lay.addLayout(top)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["#", "时间", "Prompt", "回答数", "成本(元)"])
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.itemDoubleClicked.connect(self._show_battle_detail)
        lay.addWidget(self.history_table, 1)
        return page

    def _load_history(self):
        rows = store.list_battles(keyword=self.history_search.text().strip())
        self.history_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            values = [r["id"], r["created_at"], r["prompt"][:60], r["response_count"],
                      f"{r['total_cost'] or 0:.4f}"]
            for j, v in enumerate(values):
                item = QTableWidgetItem(str(v))
                if j == 0:
                    item.setData(Qt.UserRole, r["id"])
                self.history_table.setItem(i, j, item)

    def _show_battle_detail(self, item: QTableWidgetItem):
        battle_id = self.history_table.item(item.row(), 0).data(Qt.UserRole)
        detail = store.get_battle_detail(battle_id)
        if not detail:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(f"对战 #{battle_id} 详情")
        dlg.resize(920, 680)
        lay = QVBoxLayout(dlg)
        lay.addWidget(self._section(detail["prompt"]))
        browser = QTextBrowser()
        parts = []
        for r in detail["responses"]:
            parts.append(f"## {r['model_id']}\n\n"
                         f"延迟 {r['latency_ms']} ms · 速率 {r['tokens_per_sec']} tok/s · "
                         f"成本 ¥{r['cost_yuan'] or 0:.4f}\n\n"
                         f"{r['content'] or r['error']}\n")
        analysis = store.get_analysis(battle_id)
        if analysis:
            parts.append(f"### 自动分析\n评委：{analysis['judge_model']}\n"
                         f"结论：{analysis['summary']}\n胜者：{analysis['winner_model']}")
        browser.setMarkdown("\n\n---\n\n".join(parts))
        lay.addWidget(browser, 1)
        dlg.exec()

    # ---------------- 排行与分析页 ----------------
    def _build_analysis_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(self._section("自动评测排行榜"))
        top.addStretch(1)
        refresh = QPushButton("重新计算")
        refresh.clicked.connect(self._load_analysis)
        top.addWidget(refresh)
        report_btn = QPushButton("导出评测报告")
        report_btn.clicked.connect(self._export_report)
        top.addWidget(report_btn)
        lay.addLayout(top)

        self.consistency_label = QLabel("")
        self.consistency_label.setWordWrap(True)
        self.consistency_label.setObjectName("muted")
        lay.addWidget(self.consistency_label)

        self.dim_table = QTableWidget(0, 10)
        self.dim_table.setHorizontalHeaderLabels(
            ["模型", "严谨性", "完美度", "跑题度", "权威性", "加权总分", "胜场", "胜率", "平均速率(tok/s)", "平均延迟(ms)"])
        lay.addWidget(self.dim_table, 1)
        return page

    def _load_analysis(self):
        board = scoring.analysis_leaderboard()
        self.dim_table.setRowCount(len(board))
        for i, s in enumerate(board):
            for j, key in enumerate(["model_id", "rigor", "quality", "relevance",
                                     "authority", "weighted", "wins", "win_rate",
                                     "avg_tps", "avg_latency"]):
                val = f"{s[key]}%" if key == "win_rate" else str(s[key])
                self.dim_table.setItem(i, j, QTableWidgetItem(val))

        rep = scoring.consistency_report()
        self.consistency_label.setText(
            f"已自动分析 {rep['total_analyses']} 场：分出胜负 {rep['decided']} 场，平局 {rep['tie']} 场。"
            "所有评分均由软件自动完成，无需手动操作。")

    # ---------------- 设置页 ----------------
    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        lay = QFormLayout(page)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(14)
        lay.addRow("数据目录", QLabel(str(store.APP_DIR)))
        lay.addRow("数据库", QLabel(str(store.DB_PATH)))
        lay.addRow("自动分析维度", QLabel("严谨性 0.35 · 完美度 0.25 · 跑题度 0.20 · 权威性 0.20"))
        lay.addRow("加密方式", QLabel("API Key 优先使用 Windows DPAPI 加密，失败时回退 Fernet（仅本机）"))
        note = QLabel("说明：对战结束后，软件会自动调用评委模型对两个回答做多维评测并判定胜负，"
                      "全程无需手动评分。评委模型可在对战页选择。")
        note.setWordWrap(True)
        note.setObjectName("muted")
        lay.addRow(note)
        return page

    # ---------------- 导出 ----------------
    def _export(self, fmt: str):
        path, _ = QFileDialog.getSaveFileName(self, "导出数据集", f"model_arena.{fmt}",
                                              f"{fmt.upper()} (*.{fmt})")
        if path:
            Path(path).write_text(store.export_dataset(fmt), encoding="utf-8")
            self.statusBar().showMessage(f"已导出：{path}", 8000)

    def _export_report(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出评测报告", "model_arena_report.md",
                                              "Markdown (*.md)")
        if path:
            Path(path).write_text(scoring.markdown_report(), encoding="utf-8")
            self.statusBar().showMessage(f"报告已生成：{path}", 8000)

    def showEvent(self, event):
        super().showEvent(event)
        self._load_history()
        self._load_analysis()
