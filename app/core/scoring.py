"""自动分析：多维加权与排行榜（评分由评委模型自动完成，无需用户手动打分）。"""
from __future__ import annotations

from . import store

# 自动分析维度（由评委模型自动打分，无需用户手动评分）
DIMENSIONS = [
    ("rigor", "严谨性", "逻辑是否严密、推理有无漏洞、论证是否充分"),
    ("quality", "完美度", "整体完成质量、表达是否清晰完整"),
    ("relevance", "跑题度", "是否紧扣问题（5=完全扣题，1=严重跑题）"),
    ("authority", "权威性", "结论是否可信、有无事实依据、是否可能编造"),
]

QUICK_TAGS = ["幻觉", "事实错误", "跑题", "冗余啰嗦", "逻辑漏洞", "格式优秀", "有洞察", "代码可运行"]


def weighted_score(dims: dict, weights: dict | None = None) -> float:
    w = weights or store.DEFAULT_WEIGHTS
    return round(sum(w[k] * dims.get(k, 0) for k in w), 3)


def analysis_leaderboard() -> list[dict]:
    """基于自动分析结果（analyses 表）计算各模型排行榜。

    返回每个模型的：平均四维分、加权总分、胜场、对局数、平均 token 速率。
    """
    rows = store.list_analyses()
    agg: dict[str, dict] = {}
    for a in rows:
        detail = a.get("detail") or {}
        winner = a.get("winner_model") or "tie"
        for slot, m in detail.items():
            if slot in ("winner", "summary") or not isinstance(m, dict):
                continue
            model_id = m.get("model_id") or slot
            entry = agg.setdefault(model_id, {
                "model_id": model_id, "rigor": 0.0, "quality": 0.0,
                "relevance": 0.0, "authority": 0.0, "weighted": 0.0,
                "count": 0, "wins": 0, "tps_sum": 0.0, "latency_sum": 0.0,
            })
            entry["rigor"] += m.get("rigor", 0)
            entry["quality"] += m.get("quality", 0)
            entry["relevance"] += m.get("relevance", 0)
            entry["authority"] += m.get("authority", 0)
            entry["weighted"] += weighted_score(
                {"rigor": m.get("rigor", 0), "quality": m.get("quality", 0),
                 "relevance": m.get("relevance", 0), "authority": m.get("authority", 0)})
            entry["tps_sum"] += m.get("tokens_per_sec") or 0
            entry["latency_sum"] += m.get("latency_ms") or 0
            entry["count"] += 1
            if winner == slot:
                entry["wins"] += 1
    result = []
    for m in agg.values():
        n = m["count"] or 1
        result.append({
            "model_id": m["model_id"],
            "rigor": round(m["rigor"] / n, 2),
            "quality": round(m["quality"] / n, 2),
            "relevance": round(m["relevance"] / n, 2),
            "authority": round(m["authority"] / n, 2),
            "weighted": round(m["weighted"] / n, 2),
            "count": m["count"],
            "wins": m["wins"],
            "win_rate": round(100.0 * m["wins"] / n, 1),
            "avg_tps": round(m["tps_sum"] / n, 2),
            "avg_latency": round(m["latency_sum"] / n),
        })
    return sorted(result, key=lambda x: -x["weighted"])


def consistency_report() -> dict:
    """评分可信度体检（基于自动分析结果）。"""
    rows = store.list_analyses()
    total = len(rows)
    wins = sum(1 for a in rows if (a.get("winner_model") or "tie") != "tie")
    return {
        "total_analyses": total,
        "decided": wins,
        "tie": total - wins,
        "coverage": 100.0 if total else 0.0,
    }


def markdown_report() -> str:
    """一键生成评测报告（Markdown），可直接贴进 README / 博客。"""
    board = analysis_leaderboard()
    report = consistency_report()
    lines = ["# Model Arena 自动评测报告", "",
             f"- 分析场次：{report['total_analyses']}，其中分出胜负 {report['decided']} 场，平局 {report['tie']} 场",
             "", "## 模型综合排行", "",
             "| 模型 | 严谨性 | 完美度 | 跑题度 | 权威性 | 加权总分 | 胜场 | 胜率 | 平均速率(tok/s) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in board:
        lines.append(f"| {s['model_id']} | {s['rigor']} | {s['quality']} | {s['relevance']} | "
                     f"{s['authority']} | {s['weighted']} | {s['wins']}/{s['count']} | "
                     f"{s['win_rate']}% | {s['avg_tps']} |")
    return "\n".join(lines) + "\n"
