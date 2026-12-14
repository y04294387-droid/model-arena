"""本地持久化：SQLite + API Key 加密。

设计要点：
- 模型在 UI 中直接显示真实名称（model_id），不匿名
- API Key 优先用 Windows DPAPI 加密（与用户账户绑定），不可用时回退 Fernet
- 自动分析结果存于 analyses 表（评委模型四维打分）
"""
from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes as wt
import json
import os
import sqlite3
import threading
from pathlib import Path

APP_DIR = Path(os.environ.get("MODEL_ARENA_HOME", Path.home() / ".model-arena"))
DB_PATH = APP_DIR / "arena.db"
_lock = threading.RLock()  # 可重入锁，避免 get_battle_detail 等嵌套调用死锁

SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  alias       TEXT NOT NULL,          -- 匿名代号 A/B/C
  provider    TEXT DEFAULT 'custom',  -- 自定义来源名（可选）
  base_url    TEXT NOT NULL,
  model_id    TEXT NOT NULL,          -- 真实模型 ID，仅揭晓后展示
  api_key_enc TEXT NOT NULL,
  price_in    REAL DEFAULT 0,         -- 每百万输入 token 价格（元），用于成本估算
  price_out   REAL DEFAULT 0,
  enabled     INTEGER DEFAULT 1,
  created_at  TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS battles (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  prompt        TEXT NOT NULL,
  system_prompt TEXT DEFAULT '',
  temperature   REAL DEFAULT 0.7,
  blind         INTEGER DEFAULT 1,
  swap_round    INTEGER DEFAULT 0,    -- 是否为位置交换复测轮
  parent_id     INTEGER,              -- 位置交换复测指向原对战
  created_at    TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS responses (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  battle_id         INTEGER NOT NULL REFERENCES battles(id),
  model_pk          INTEGER NOT NULL REFERENCES models(id),
  slot              TEXT NOT NULL,    -- 参战顺序代号（保留用于内部，不再对外显示匿名）
  position          INTEGER DEFAULT 0,-- 0=左 1=右
  content           TEXT DEFAULT '',
  reasoning_content TEXT DEFAULT '',  -- 思考内容（思考完成后可清空展示）
  latency_ms        INTEGER,
  ttft_ms           INTEGER,          -- 首 token 延迟
  tokens_per_sec    REAL DEFAULT 0,   -- 每秒 token 速率
  reasoning_tokens_per_sec REAL DEFAULT 0,
  prompt_tokens     INTEGER,
  completion_tokens INTEGER,
  cost_yuan         REAL DEFAULT 0,
  error             TEXT,
  created_at        TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS ratings (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  response_id  INTEGER NOT NULL REFERENCES responses(id),
  accuracy     INTEGER DEFAULT 0,     -- 准确性 1-5
  relevance    INTEGER DEFAULT 0,     -- 相关性 1-5
  fluency      INTEGER DEFAULT 0,     -- 流畅性 1-5
  safety       INTEGER DEFAULT 0,     -- 安全性 1-5
  weighted     REAL DEFAULT 0,        -- 加权总分
  is_winner    INTEGER DEFAULT 0,
  tags         TEXT DEFAULT '[]',     -- 快捷标签 JSON
  note         TEXT DEFAULT '',
  confidence   INTEGER DEFAULT 3,     -- 评分者置信度 1-5
  created_at   TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS analyses (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  battle_id    INTEGER NOT NULL REFERENCES battles(id),
  judge_model  TEXT DEFAULT '',       -- 评委模型 ID（自动分析使用的模型）
  winner_model TEXT DEFAULT '',       -- 判定获胜的模型 ID
  summary      TEXT DEFAULT '',       -- 结论摘要
  detail       TEXT DEFAULT '',       -- 各维度详细分析（JSON）
  created_at   TEXT DEFAULT (datetime('now','localtime'))
);

CREATE INDEX IF NOT EXISTS idx_resp_battle ON responses(battle_id);
CREATE INDEX IF NOT EXISTS idx_rating_resp ON ratings(response_id);
CREATE INDEX IF NOT EXISTS idx_analysis_battle ON analyses(battle_id);
"""

DEFAULT_WEIGHTS = {"rigor": 0.35, "quality": 0.25, "relevance": 0.20, "authority": 0.20}


# ---------------- 加密（DPAPI 优先，Fernet 兜底） ----------------

class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi_encrypt(data: bytes) -> bytes:
    blob_in = _DATA_BLOB(len(data), ctypes.cast(ctypes.create_string_buffer(data), ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(byref := blob_in, None, None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("DPAPI encrypt failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def _dpapi_decrypt(data: bytes) -> bytes:
    blob_in = _DATA_BLOB(len(data), ctypes.cast(ctypes.create_string_buffer(data), ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(blob_in, None, None, None, None, 0, ctypes.byref(blob_out)):
        raise OSError("DPAPI decrypt failed")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob_out.pbData)


def _fernet():
    from cryptography.fernet import Fernet
    key_file = APP_DIR / ".secret_key"
    if not key_file.exists():
        APP_DIR.mkdir(parents=True, exist_ok=True)
        key_file.write_bytes(Fernet.generate_key())
    return Fernet(key_file.read_bytes())


def encrypt_secret(plain: str) -> str:
    if not plain:
        return ""
    try:
        return "dpapi:" + base64.b64encode(_dpapi_encrypt(plain.encode("utf-8"))).decode()
    except Exception:
        return "fernet:" + _fernet().encrypt(plain.encode("utf-8")).decode()


def decrypt_secret(token: str) -> str:
    if not token:
        return ""
    if token.startswith("dpapi:"):
        return _dpapi_decrypt(base64.b64decode(token[6:])).decode("utf-8")
    if token.startswith("fernet:"):
        return _fernet().decrypt(token[7:].encode()).decode("utf-8")
    return token


# ---------------- 基础 DB ----------------

def _migrate(conn: sqlite3.Connection) -> None:
    """轻量列迁移：为老版本数据库补齐新增列（幂等）。"""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(responses)").fetchall()}
    additions = {
        "reasoning_content": "TEXT DEFAULT ''",
        "ttft_ms": "INTEGER",
        "tokens_per_sec": "REAL DEFAULT 0",
        "reasoning_tokens_per_sec": "REAL DEFAULT 0",
    }
    for name, decl in additions.items():
        if name not in cols:
            conn.execute(f"ALTER TABLE responses ADD COLUMN {name} {decl}")


def init_db() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    with _lock, _conn() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


# ---------------- 模型 ----------------

def add_model(base_url: str, model_id: str, api_key: str, provider: str = "custom") -> int:
    with _lock, _conn() as conn:
        count = conn.execute("SELECT COUNT(*) FROM models").fetchone()[0]
        alias = chr(ord("A") + count % 26)
        cur = conn.execute(
            "INSERT INTO models (alias, provider, base_url, model_id, api_key_enc) VALUES (?,?,?,?,?)",
            (alias, provider, base_url.rstrip("/"), model_id, encrypt_secret(api_key)),
        )
        return cur.lastrowid


def list_models(only_enabled: bool = True) -> list[dict]:
    sql = "SELECT * FROM models" + (" WHERE enabled=1" if only_enabled else "") + " ORDER BY id"
    with _lock, _conn() as conn:
        return [dict(r) for r in conn.execute(sql).fetchall()]


def get_model_key(model_pk: int) -> str:
    with _lock, _conn() as conn:
        row = conn.execute("SELECT api_key_enc FROM models WHERE id=?", (model_pk,)).fetchone()
        return decrypt_secret(row["api_key_enc"]) if row else ""


def remove_model(model_pk: int) -> None:
    with _lock, _conn() as conn:
        conn.execute("UPDATE models SET enabled=0 WHERE id=?", (model_pk,))


def update_price(model_pk: int, price_in: float, price_out: float) -> None:
    with _lock, _conn() as conn:
        conn.execute("UPDATE models SET price_in=?, price_out=? WHERE id=?", (price_in, price_out, model_pk))


# ---------------- 对战 ----------------

def create_battle(prompt: str, system_prompt: str, temperature: float,
                  blind: bool, swap_round: int = 0, parent_id: int | None = None) -> int:
    with _lock, _conn() as conn:
        cur = conn.execute(
            "INSERT INTO battles (prompt, system_prompt, temperature, blind, swap_round, parent_id) VALUES (?,?,?,?,?,?)",
            (prompt, system_prompt, temperature, int(blind), swap_round, parent_id),
        )
        return cur.lastrowid


def save_response(battle_id: int, model_pk: int, slot: str, position: int, content: str,
                  latency_ms: int | None, usage: dict, error: str | None, cost_yuan: float = 0.0,
                  reasoning_content: str = "", ttft_ms: int | None = None,
                  tokens_per_sec: float = 0.0, reasoning_tokens_per_sec: float = 0.0) -> int:
    with _lock, _conn() as conn:
        cur = conn.execute(
            """INSERT INTO responses (battle_id, model_pk, slot, position, content, reasoning_content,
                                      latency_ms, ttft_ms, tokens_per_sec, reasoning_tokens_per_sec,
                                      prompt_tokens, completion_tokens, cost_yuan, error)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (battle_id, model_pk, slot, position, content, reasoning_content,
             latency_ms, ttft_ms, tokens_per_sec, reasoning_tokens_per_sec,
             usage.get("prompt_tokens"), usage.get("completion_tokens"), cost_yuan, error),
        )
        return cur.lastrowid


def get_responses(battle_id: int) -> list[dict]:
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT r.*, m.alias, m.model_id, m.base_url, m.provider
               FROM responses r JOIN models m ON m.id = r.model_pk
               WHERE r.battle_id=? ORDER BY r.position""",
            (battle_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def save_rating(response_id: int, dims: dict, is_winner: bool, tags: list[str],
                note: str, confidence: int = 3) -> None:
    weighted = round(sum(DEFAULT_WEIGHTS[k] * dims.get(k, 0) for k in DEFAULT_WEIGHTS), 3)
    with _lock, _conn() as conn:
        conn.execute(
            """INSERT INTO ratings (response_id, accuracy, relevance, fluency, safety,
                                    weighted, is_winner, tags, note, confidence)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (response_id, dims.get("accuracy", 0), dims.get("relevance", 0),
             dims.get("fluency", 0), dims.get("safety", 0), weighted,
             int(is_winner), json.dumps(tags, ensure_ascii=False), note, confidence),
        )


def save_analysis(battle_id: int, judge_model: str, winner_model: str,
                  summary: str, detail: dict) -> int:
    with _lock, _conn() as conn:
        cur = conn.execute(
            """INSERT INTO analyses (battle_id, judge_model, winner_model, summary, detail)
               VALUES (?,?,?,?,?)""",
            (battle_id, judge_model, winner_model, summary, json.dumps(detail, ensure_ascii=False)),
        )
        return cur.lastrowid


def get_analysis(battle_id: int) -> dict | None:
    with _lock, _conn() as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE battle_id=? ORDER BY id DESC LIMIT 1", (battle_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        try:
            d["detail"] = json.loads(d["detail"]) if d["detail"] else {}
        except Exception:
            d["detail"] = {}
        return d


def list_analyses() -> list[dict]:
    """返回所有自动分析结果，并附带每个 slot 对应的真实 model_id。"""
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT a.battle_id, a.judge_model, a.winner_model, a.summary, a.detail
               FROM analyses a ORDER BY a.id"""
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            try:
                d["detail"] = json.loads(d["detail"]) if d["detail"] else {}
            except Exception:
                d["detail"] = {}
            # 把 slot 映射到真实 model_id
            resp_rows = conn.execute(
                """SELECT r.slot, m.model_id FROM responses r
                   JOIN models m ON m.id=r.model_pk WHERE r.battle_id=?""", (d["battle_id"],)
            ).fetchall()
            slot_map = {x["slot"]: x["model_id"] for x in resp_rows}
            for slot, m in d["detail"].items():
                if isinstance(m, dict) and slot in slot_map:
                    m["model_id"] = slot_map[slot]
            result.append(d)
        return result


def list_battles(limit: int = 100, keyword: str = "") -> list[dict]:
    like = f"%{keyword}%"
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT b.id, b.prompt, b.created_at, b.blind, b.swap_round,
                      COUNT(r.id) AS response_count,
                      GROUP_CONCAT(m.model_id, ' / ') AS models,
                      SUM(r.cost_yuan) AS total_cost
               FROM battles b
               LEFT JOIN responses r ON r.battle_id=b.id
               LEFT JOIN models m ON m.id=r.model_pk
               WHERE b.prompt LIKE ?
               GROUP BY b.id ORDER BY b.id DESC LIMIT ?""",
            (like, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_battle_detail(battle_id: int) -> dict | None:
    with _lock, _conn() as conn:
        b = conn.execute("SELECT * FROM battles WHERE id=?", (battle_id,)).fetchone()
        if not b:
            return None
        detail = dict(b)
        detail["responses"] = []
        for r in get_responses(battle_id):
            ratings = conn.execute(
                "SELECT * FROM ratings WHERE response_id=? ORDER BY id", (r["id"],)
            ).fetchall()
            r["ratings"] = [dict(x) for x in ratings]
            detail["responses"].append(r)
        return detail


def rating_history() -> list[dict]:
    """供积分算法使用：每场对局的参战模型与 winner 标记。"""
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT r.battle_id, r.model_pk, r.position, m.model_id,
                      COALESCE((SELECT MAX(t.is_winner) FROM ratings t WHERE t.response_id=r.id),0) AS is_winner,
                      COALESCE((SELECT MAX(t.weighted) FROM ratings t WHERE t.response_id=r.id),0) AS weighted
               FROM responses r JOIN models m ON m.id=r.model_pk
               WHERE r.error IS NULL ORDER BY r.battle_id, r.position"""
        ).fetchall()
        return [dict(r) for r in rows]


def dimension_stats() -> list[dict]:
    """各模型在四个维度上的平均分（评分深度分析）。"""
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT m.model_id,
                      COUNT(t.id) AS rated,
                      ROUND(AVG(t.accuracy),2) AS accuracy,
                      ROUND(AVG(t.relevance),2) AS relevance,
                      ROUND(AVG(t.fluency),2) AS fluency,
                      ROUND(AVG(t.safety),2) AS safety,
                      ROUND(AVG(t.weighted),2) AS weighted,
                      ROUND(AVG(t.confidence),2) AS confidence,
                      SUM(t.is_winner) AS wins
               FROM ratings t
               JOIN responses r ON r.id=t.response_id
               JOIN models m ON m.id=r.model_pk
               GROUP BY m.model_id ORDER BY weighted DESC"""
        ).fetchall()
        return [dict(r) for r in rows]


def position_bias() -> dict:
    """位置偏差：统计左/右位置被标为最佳的比例，辅助发现评分偏见。"""
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT r.position, COUNT(*) AS wins FROM ratings t
               JOIN responses r ON r.id=t.response_id
               WHERE t.is_winner=1 GROUP BY r.position"""
        ).fetchall()
        data = {r["position"]: r["wins"] for r in rows}
        total = sum(data.values()) or 1
        return {
            "left_wins": data.get(0, 0), "right_wins": data.get(1, 0),
            "left_ratio": round(100.0 * data.get(0, 0) / total, 1),
            "right_ratio": round(100.0 * data.get(1, 0) / total, 1),
        }


def export_dataset(fmt: str = "json") -> str:
    with _lock, _conn() as conn:
        rows = conn.execute(
            """SELECT b.id AS battle_id, b.prompt, b.temperature, b.swap_round, b.created_at,
                      m.model_id, r.slot, r.position, r.content, r.latency_ms,
                      r.prompt_tokens, r.completion_tokens, r.cost_yuan, r.error,
                      t.accuracy, t.relevance, t.fluency, t.safety, t.weighted,
                      t.is_winner, t.tags, t.note, t.confidence
               FROM battles b
               JOIN responses r ON r.battle_id=b.id
               JOIN models m ON m.id=r.model_pk
               LEFT JOIN ratings t ON t.response_id=r.id
               ORDER BY b.id, r.position"""
        ).fetchall()
        data = [dict(r) for r in rows]
    if fmt == "csv":
        import csv, io
        buf = io.StringIO()
        if data:
            w = csv.DictWriter(buf, fieldnames=list(data[0].keys()))
            w.writeheader()
            w.writerows(data)
        return buf.getvalue()
    return json.dumps(data, ensure_ascii=False, indent=2)
