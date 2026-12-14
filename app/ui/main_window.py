"""Model Arena 桌面版主窗口：对战 / 历史 / 排行与分析 / 设置。"""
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

from ..core import api, prompts, scoring, store
from .add_model_dialog import AddModelDialog
from .widgets import ModelCard, RatingPanel


# ---------------------------------------------------------------- 对战线程
class BattleThread(QThread):
    delta = Signal(int, str)          # model_pk, text
    model_done = Signal(int, dict)    # model_pk, meta
    model_error = Signal(int, str)
    completed = Signal(int)           # battle_id

    def __init__(self, models: list[dict], prompt: str, system_prompt: str,
                 temperature: float, blind: bool, swap_round: int = 0,
                 parent_id: int | None = None):
        super().__init__()
        self.models, self.prompt, self.system_prompt = models, prompt, system_prompt
        self.temperature, self.blind = temperature, blind
        self.swap_round, self.parent_id = swap_round, parent_id

    def run(self):
        battle_id = store.create_battle(
            self.prompt, self.system_prompt, self.temperature,
            self.blind, self.swap_round, self.parent_id,
        )
        messages = ([{"role": "system", "content": self.system_prompt}] if self.system_prompt.strip() else []) + [
            {"role": "user", "content": self.prompt}
        ]
        events: queue.Queue = queue.Queue()

        def worker(position: int, m: dict):
            key = store.get_model_key(m["id"])
            parts: list[str] = []
            final: dict = {}
            for ev in api.stream_chat(m["base_url"], key, m["model_id"], messages, self.temperature):
                if ev["type"] == "delta":
                    parts.append(ev["text"])
                    events.put(("delta", m["id"], ev["text"]))
                else:
                    final = ev
            usage = final.get("usage") or {}
            cost = api.estimate_cost(m.get("price_in", 0), m.get("price_out", 0), usage)
            resp_id = store.save_response(
                battle_id, m["id"], m["alias"], position, "".join(parts),
                final.get("latency_ms"), usage, final.get("error"), cost,
            )
            meta = {"latency_ms": final.get("latency_ms"), "usage": usage,
                    "cost": cost, "response_id": resp_id}
            events.put(("error" if final.get("error") else "done", m["id"],
                        final.get("error") or meta))

        with ThreadPoolExecutor(max_workers=max(1, len(self.models))) as pool:
            futures = [pool.submit(worker, pos, m) for pos, m in enumerate(self.models)]
            finished = 0
            while finished < len(futures):
                kind, pk, payload = events.get()
                if kind == "delta":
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


class BatchThread(QThread):
    progress = Signal(int, int, str)   # done, total, current_prompt
    finished_all = Signal(int)         # 完成的对局数

    def __init__(self, models: list[dict], prompt_list: list[str], temperature: float):
        super().__init__()
        self.models, self.prompt_list, self.temperature = models, prompt_list, temperature

    def run(self):
        done = 0
        for prompt in self.prompt_list:
            self.progress.emit(done, len(self.prompt_list), prompt)
            battle_id = store.create_battle(prompt, "", self.temperature, False)
            messages = [{"role": "user", "content": prompt}]

            def worker(position: int, m: dict):
                key = store.get_model_key(m["id"])
                parts, final = [], {}
                for ev in api.stream_chat(m["base_url"], key, m["model_id"], messages, self.temperature):
                    if ev["type"] == "delta":
                        parts.append(ev["text"])
                    else:
                        final = ev
                usage = final.get("usage") or {}
                store.save_response(
                    battle_id, m["id"], m["alias"], position, "".join(parts),
                    final.get("latency_ms"), usage, final.get("error"),
                    api.estimate_cost(m.get("price_in", 0), m.get("price_out", 0), usage),
                )

            with ThreadPoolExecutor(max_workers=max(1, len(self.models))) as pool:
                list(pool.map(lambda pm: worker(pm[0], pm[1]), enumerate(self.models)))
            done += 1
        self.finished_all.emit(done)


# ---------------------------------------------------------------- 主窗口
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        store.init_db()
        self.setWindowTitle("Model Arena · 多模型评测工作台")
        self.resize(1280, 860)

        self.cards: dict[int, ModelCard] = {}
        self.panels: dict[int, RatingPanel] = {}
        self.response_ids: dict[int, int] = {}
        self.current_battle_id: int | None = None
        self.last_battle_id: int | None = None
        self.battle_thread: BattleThread | None = None
        self.batch_thread: BatchThread | None = None

        self._build_menu()
        tabs = QTabWidget()
        tabs.addTab(self._build_battle_tab(), "对战")
        tabs.addTab(self._build_history_tab(), "历史")
        tabs.addTab(self._build_analysis_tab(), "排行与分析")
        tabs.addTab(self._build_settings_tab(), "设置")
        self.setCentralWidget(tabs)
        self.tabs = tabs
        self.statusBar().showMessage("就绪 · 模型名称保持匿名，评分后可揭晓")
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
            "Model Arena 桌面版 v1.0\n\n多模型匿名对比评测 · 多维评分 · Elo / Bradley-Terry 积分\n"
            "所有数据保存在本机，API Key 加密存储。"))
        help_menu.addAction(about)

    # ---------------- 对战页 ----------------
    def _build_battle_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(12)

        # 模型区：匿名展示，默认只有一个模型槽位
        model_head = QHBoxLayout()
        model_head.addWidget(self._section("参战模型"))
        hint = QLabel("（匿名显示，名称在评分后揭晓）")
        hint.setObjectName("muted")
        model_head.addWidget(hint)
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
        self.model_list.setMaximumHeight(110)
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
        self.blind_check = QCheckBox("盲评（隐藏名称）")
        self.blind_check.setChecked(True)
        opts.addWidget(self.blind_check)
        opts.addWidget(QLabel("Temperature"))
        self.temp_spin = QDoubleSpinBox()
        self.temp_spin.setRange(0, 2)
        self.temp_spin.setSingleStep(0.1)
        self.temp_spin.setValue(0.7)
        opts.addWidget(self.temp_spin)
        opts.addWidget(QLabel("题库"))
        self.set_combo = QComboBox()
        for s in prompts.all_sets():
            self.set_combo.addItem(f"{s['name']}（{len(s['prompts'])} 题）", s["id"])
        opts.addWidget(self.set_combo)
        self.batch_btn = QPushButton("批量对战")
        self.batch_btn.clicked.connect(self._run_batch)
        opts.addWidget(self.batch_btn)
        opts.addStretch(1)
        self.run_btn = QPushButton("开始对战")
        self.run_btn.setObjectName("primary")
        self.run_btn.clicked.connect(self._run_battle)
        self.swap_btn = QPushButton("位置交换复测")
        self.swap_btn.setToolTip("用同一问题再打一轮，交换左右位置，检验评分是否受位置影响")
        self.swap_btn.setEnabled(False)
        self.swap_btn.clicked.connect(self._run_swap)
        opts.addWidget(self.swap_btn)
        opts.addWidget(self.run_btn)
        lay.addLayout(opts)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        lay.addWidget(self.progress)

        # 结果区（匿名卡片 + 评分面板）
        self.result_area = QScrollArea()
        self.result_area.setWidgetResizable(True)
        self.result_container = QWidget()
        self.result_layout = QHBoxLayout(self.result_container)
        self.result_layout.setSpacing(12)
        self.result_area.setWidget(self.result_container)
        lay.addWidget(self.result_area, 1)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.reveal_btn = QPushButton("揭晓名称")
        self.reveal_btn.setEnabled(False)
        self.reveal_btn.clicked.connect(self._reveal)
        self.submit_btn = QPushButton("提交评分")
        self.submit_btn.setObjectName("primary")
        self.submit_btn.setEnabled(False)
        self.submit_btn.clicked.connect(self._submit_ratings)
        actions.addWidget(self.reveal_btn)
        actions.addWidget(self.submit_btn)
        lay.addLayout(actions)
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
            # 只显示匿名代号，不显示名称
            item = QListWidgetItem(f"{m['alias']}  ·  已就绪")
            item.setData(Qt.UserRole, m["id"])
            self.model_list.addItem(item)
        if not models:
            item = QListWidgetItem("尚未添加模型，点击右上角「＋ 添加模型」开始")
            item.setFlags(Qt.NoItemFlags)
            self.model_list.addItem(item)

    def _open_add_model(self):
        dlg = AddModelDialog(self)
        if dlg.exec() == QDialog.Accepted:
            store.add_model(dlg.base_url, dlg.model_id, dlg.api_key)
            self._reload_models()
            self.statusBar().showMessage(f"添加成功：模型 {dlg.model_id} 已加入（界面保持匿名）", 6000)
            QMessageBox.information(self, "添加成功", f"模型已添加成功。\n\n调用地址：{dlg.base_url}\n模型：{dlg.model_id}\n\n主界面将以匿名代号显示。")

    def _remove_selected_model(self):
        for item in self.model_list.selectedItems():
            pk = item.data(Qt.UserRole)
            if pk:
                store.remove_model(pk)
        self._reload_models()

    def _selected_models(self) -> list[dict]:
        models = {m["id"]: m for m in store.list_models()}
        selected = []
        for i in range(self.model_list.count()):
            item = self.model_list.item(i)
            pk = item.data(Qt.UserRole)
            if pk and (item.isSelected() or self.model_list.count() == 1):
                selected.append(models[pk])
        if not selected:  # 未手动选择时默认使用全部模型
            selected = list(models.values())
        return selected

    # ---------------- 对战 ----------------
    def _clear_results(self):
        while self.result_layout.count():
            w = self.result_layout.takeAt(0).widget()
            if w:
                w.deleteLater()
        self.cards, self.panels, self.response_ids = {}, {}, {}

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
        for pos, m in enumerate(models):
            col = QVBoxLayout()
            card = ModelCard(m["alias"])
            panel = RatingPanel()
            panel.setVisible(False)
            col.addWidget(card, 1)
            col.addWidget(panel)
            holder = QWidget()
            holder.setLayout(col)
            self.result_layout.addWidget(holder)
            self.cards[m["id"]] = card
            self.panels[m["id"]] = panel

        self.run_btn.setEnabled(False)
        self.battle_thread = BattleThread(
            models, prompt, self.system_edit.text(), self.temp_spin.value(),
            self.blind_check.isChecked(),
        )
        t = self.battle_thread
        t.delta.connect(lambda pk, text: self.cards[pk].append_text(text))
        t.model_done.connect(self._on_model_done)
        t.model_error.connect(lambda pk, err: self.cards[pk].setPlainText("调用失败：" + err))
        t.completed.connect(self._on_battle_complete)
        t.start()

    def _on_model_done(self, pk: int, meta: dict):
        parts = []
        if meta.get("latency_ms") is not None:
            parts.append(f"{meta['latency_ms']} ms")
        usage = meta.get("usage") or {}
        if usage.get("completion_tokens"):
            parts.append(f"{usage['completion_tokens']} tokens")
        if meta.get("cost"):
            parts.append(f"¥{meta['cost']:.4f}")
        self.cards[pk].set_meta(" · ".join(parts))
        self.response_ids[pk] = meta["response_id"]

    def _on_battle_complete(self, battle_id: int):
        self.current_battle_id = battle_id
        self.last_battle_id = battle_id
        self.run_btn.setEnabled(True)
        self.swap_btn.setEnabled(True)
        for panel in self.panels.values():
            panel.setVisible(True)
        self.submit_btn.setEnabled(True)
        self.reveal_btn.setEnabled(True)
        self.statusBar().showMessage(f"对战 #{battle_id} 完成，请为各回答评分", 8000)

    def _run_swap(self):
        if not self.last_battle_id:
            return
        detail = store.get_battle_detail(self.last_battle_id)
        if not detail:
            return
        models_by_pk = {m["id"]: m for m in store.list_models()}
        # 反转模型顺序 → 左右位置交换
        pks = [r["model_pk"] for r in detail["responses"]][::-1]
        models = [models_by_pk[pk] for pk in pks if pk in models_by_pk]
        if not models:
            return
        self._clear_results()
        for m in models:
            col = QVBoxLayout()
            card = ModelCard(m["alias"])
            panel = RatingPanel()
            panel.setVisible(False)
            col.addWidget(card, 1)
            col.addWidget(panel)
            holder = QWidget()
            holder.setLayout(col)
            self.result_layout.addWidget(holder)
            self.cards[m["id"]] = card
            self.panels[m["id"]] = panel
        self.run_btn.setEnabled(False)
        self.battle_thread = BattleThread(
            models, detail["prompt"], detail["system_prompt"], detail["temperature"],
            detail["blind"], swap_round=1, parent_id=self.last_battle_id,
        )
        t = self.battle_thread
        t.delta.connect(lambda pk, text: self.cards[pk].append_text(text))
        t.model_done.connect(self._on_model_done)
        t.model_error.connect(lambda pk, err: self.cards[pk].setPlainText("调用失败：" + err))
        t.completed.connect(self._on_battle_complete)
        t.start()
        self.statusBar().showMessage("位置交换复测中：已交换模型位置，用于检验位置偏差", 6000)

    def _submit_ratings(self):
        saved = 0
        for pk, panel in self.panels.items():
            if pk not in self.response_ids or not panel.has_input():
                continue
            r = panel.to_rating()
            store.save_rating(self.response_ids[pk], r["dims"], r["is_winner"],
                              r["tags"], r["note"], r["confidence"])
            saved += 1
        if saved:
            self.statusBar().showMessage(f"已保存 {saved} 条多维评分", 6000)
            QMessageBox.information(self, "已保存", f"{saved} 条评分已写入本地数据集。")
        else:
            QMessageBox.information(self, "提示", "请先为至少一个回答打分或写评价")

    def _reveal(self):
        if not self.current_battle_id:
            return
        for r in store.get_responses(self.current_battle_id):
            card = self.cards.get(r["model_pk"])
            if card:
                card.reveal(r["model_id"])
        self.reveal_btn.setEnabled(False)

    # ---------------- 批量 ----------------
    def _run_batch(self):
        models = self._selected_models()
        if not models:
            QMessageBox.information(self, "提示", "请先添加模型")
            return
        set_id = self.set_combo.currentData()
        target = next((s for s in prompts.all_sets() if s["id"] == set_id), None)
        if not target:
            return
        self.progress.setVisible(True)
        self.progress.setRange(0, len(target["prompts"]))
        self.progress.setValue(0)
        self.batch_btn.setEnabled(False)
        self.batch_thread = BatchThread(models, target["prompts"], self.temp_spin.value())
        self.batch_thread.progress.connect(self._on_batch_progress)
        self.batch_thread.finished_all.connect(self._on_batch_done)
        self.batch_thread.start()

    def _on_batch_progress(self, done: int, total: int, current: str):
        self.progress.setValue(done)
        self.statusBar().showMessage(f"批量对战 {done + 1}/{total}：{current[:30]}…")

    def _on_batch_done(self, count: int):
        self.progress.setValue(self.progress.maximum())
        self.batch_btn.setEnabled(True)
        self.statusBar().showMessage(f"批量对战完成，共 {count} 场，可到「历史」页查看并补评分", 10000)
        self._load_history()

    # ---------------- 历史页 ----------------
    def _build_history_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 16, 16, 16)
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
        dlg.resize(900, 640)
        lay = QVBoxLayout(dlg)
        lay.addWidget(self._section(detail["prompt"]))
        browser = QTextBrowser()
        parts = []
        for r in detail["responses"]:
            parts.append(f"## {r['alias']} · {r['model_id']}\n\n"
                         f"延迟 {r['latency_ms']} ms · 成本 ¥{r['cost_yuan'] or 0:.4f}\n\n"
                         f"{r['content'] or r['error']}\n")
            for t in r["ratings"]:
                parts.append(f"> 评分：加权 {t['weighted']}（准确 {t['accuracy']} / 相关 {t['relevance']} / "
                             f"流畅 {t['fluency']} / 安全 {t['safety']}）"
                             f"{' · 🏆最佳' if t['is_winner'] else ''}\n> {t['note']}\n")
        browser.setPlainText("\n\n---\n\n".join(parts))
        lay.addWidget(browser, 1)
        dlg.exec()

    # ---------------- 排行与分析页 ----------------
    def _build_analysis_tab(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(10)
        top = QHBoxLayout()
        top.addWidget(self._section("多维评分与积分"))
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

        self.dim_table = QTableWidget(0, 8)
        self.dim_table.setHorizontalHeaderLabels(
            ["模型", "准确性", "相关性", "流畅性", "安全性", "加权总分", "最佳次数", "评分置信度"])
        lay.addWidget(self.dim_table, 1)

        bottom = QHBoxLayout()
        self.elo_table = QTableWidget(0, 4)
        self.elo_table.setHorizontalHeaderLabels(["Elo · 模型", "积分", "对局", "胜率"])
        self.bt_table = QTableWidget(0, 4)
        self.bt_table.setHorizontalHeaderLabels(["Bradley-Terry · 模型", "强度", "对局", "胜率"])
        bottom.addWidget(self.elo_table, 1)
        bottom.addWidget(self.bt_table, 1)
        lay.addLayout(bottom, 1)
        return page

    def _load_analysis(self):
        stats = store.dimension_stats()
        self.dim_table.setRowCount(len(stats))
        for i, s in enumerate(stats):
            for j, key in enumerate(["model_id", "accuracy", "relevance", "fluency",
                                     "safety", "weighted", "wins", "confidence"]):
                self.dim_table.setItem(i, j, QTableWidgetItem(str(s.get(key, "-"))))

        for table, rows, keys in [
            (self.elo_table, scoring.elo(), ["model_id", "elo", "games", "win_rate"]),
            (self.bt_table, scoring.bradley_terry(), ["model_id", "bt_score", "games", "win_rate"]),
        ]:
            table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for j, k in enumerate(keys):
                    val = f"{r[k]}%" if k == "win_rate" else str(r[k])
                    table.setItem(i, j, QTableWidgetItem(val))

        rep = scoring.consistency_report()
        text = (f"评分覆盖率 {rep['coverage']}%（{rep['rated_responses']}/{rep['total_responses']}） · "
                f"位置胜率：左 {rep['position_bias']['left_ratio']}% / 右 {rep['position_bias']['right_ratio']}%")
        if rep["position_warning"]:
            text += "　⚠️ 检测到位置偏好，建议使用「位置交换复测」校正"
        self.consistency_label.setText(text)

    # ---------------- 设置页 ----------------
    def _build_settings_tab(self) -> QWidget:
        page = QWidget()
        lay = QFormLayout(page)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)
        lay.addRow("数据目录", QLabel(str(store.APP_DIR)))
        lay.addRow("数据库", QLabel(str(store.DB_PATH)))
        lay.addRow("评分权重", QLabel("准确性 0.35 · 相关性 0.25 · 流畅性 0.20 · 安全性 0.20"))
        lay.addRow("加密方式", QLabel("API Key 优先使用 Windows DPAPI 加密，失败时回退 Fernet（仅本机）"))
        note = QLabel("说明：模型价格可在添加后于数据库 models 表中配置 price_in / price_out（每百万 token 元），"
                      "用于对战成本估算。后续版本将提供图形化价格编辑。")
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
