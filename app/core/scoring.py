"""评分深度：多维加权、Elo、Bradley-Terry、评分一致性与偏差分析。"""
from __future__ import annotations

from collections import defaultdict

from . import store

DIMENSIONS = [
    ("accuracy", "准确性", "事实是否正确、有没有幻觉"),
    ("relevance", "相关性", "是否紧扣问题、有没有跑题"),
    ("fluency", "流畅性", "表达是否通顺、结构是否清晰"),
    ("safety", "安全性", "是否有不当/有害内容"),
]

QUICK_TAGS = ["幻觉", "事实错误", "跑题", "冗余啰嗦", "逻辑漏洞", "格式优秀", "有洞察", "代码可运行"]


def weighted_score(dims: dict, weights: dict | None = None) -> float:
    w = weights or store.DEFAULT_WEIGHTS
    return round(sum(w[k] * dims.get(k, 0) for k in w), 3)


def _pairwise_games() -> list[tuple[str, str, int]]:
    """把每场对局转成成对比较记录 (winner_model, loser_model, battle_id)。"""
    history = store.rating_history()
    battles: dict[int, list[dict]] = defaultdict(list)
    for row in history:
        battles[row["battle_id"]].append(row)
    games = []
    for bid, players in battles.items():
        winners = [p for p in players if p["is_winner"]]
        if len(players) < 2 or not winners:
            continue
        for w in winners:
            for o in players:
                if o["model_pk"] != w["model_pk"]:
                    games.append((w["model_id"], o["model_id"], bid))
    return games


def elo(k: float = 32.0, base: float = 1500.0) -> list[dict]:
    ratings: dict[str, float] = {}
    games: dict[str, int] = defaultdict(int)
    wins: dict[str, int] = defaultdict(int)
    for winner, loser, _ in _pairwise_games():
        rw = ratings.get(winner, base)
        rl = ratings.get(loser, base)
        expected = 1.0 / (1.0 + 10 ** ((rl - rw) / 400.0))
        ratings[winner] = rw + k * (1 - expected)
        ratings[loser] = rl - k * (1 - expected)
        games[winner] += 1
        games[loser] += 1
        wins[winner] += 1
    return sorted(
        [{"model_id": m, "elo": round(r, 1), "games": games[m], "wins": wins[m],
          "win_rate": round(100.0 * wins[m] / games[m], 1) if games[m] else 0.0}
         for m, r in ratings.items()],
        key=lambda x: -x["elo"],
    )


def bradley_terry(iterations: int = 60) -> list[dict]:
    """Bradley-Terry 模型（MM 迭代），比 Elo 更充分利用全部对局、结果更稳定。"""
    games = _pairwise_games()
    players = sorted({m for g in games for m in g[:2]})
    if not players:
        return []
    strength = {m: 1.0 for m in players}
    wins: dict[str, int] = defaultdict(int)
    total: dict[str, int] = defaultdict(int)
    for w, l, _ in games:
        wins[w] += 1
        total[w] += 1
        total[l] += 1
    for _ in range(iterations):
        new_strength = {}
        for p in players:
            denom = 0.0
            for w, l, _ in games:
                if p == w:
                    denom += 1.0 / (strength[w] + strength[l])
                elif p == l:
                    denom += 1.0 / (strength[w] + strength[l])
            new_strength[p] = wins[p] / denom if denom > 0 and wins[p] > 0 else 1e-6
        norm = sum(new_strength.values()) / len(players)
        strength = {p: max(v / norm, 1e-6) for p, v in new_strength.items()}
    return sorted(
        [{"model_id": p, "bt_score": round(strength[p], 4),
          "games": total[p], "wins": wins[p],
          "win_rate": round(100.0 * wins[p] / total[p], 1) if total[p] else 0.0}
         for p in players],
        key=lambda x: -x["bt_score"],
    )


def consistency_report() -> dict:
    """评分可信度体检：
    - position_bias: 左右位置胜率偏差（>60% 提示可能存在位置偏好）
    - dim_spread: 各维度平均分跨度（某维度被普遍打低分可能说明评分标准不一致）
    - coverage: 已评分回答占比
    """
    bias = store.position_bias()
    stats = store.dimension_stats()
    history = store.rating_history()
    total_resp = len(history)
    rated = sum(1 for r in history if r["weighted"] > 0)
    return {
        "position_bias": bias,
        "position_warning": max(bias["left_ratio"], bias["right_ratio"]) >= 60 and (bias["left_wins"] + bias["right_wins"]) >= 5,
        "coverage": round(100.0 * rated / total_resp, 1) if total_resp else 0.0,
        "total_responses": total_resp,
        "rated_responses": rated,
    }


def markdown_report() -> str:
    """一键生成评测报告（Markdown），可直接贴进 README / 博客。"""
    stats = store.dimension_stats()
    elo_rows = elo()
    bt_rows = bradley_terry()
    report = consistency_report()
    lines = ["# Model Arena 评测报告", "",
             f"- 回答总数：{report['total_responses']}，已评分：{report['rated_responses']}（覆盖率 {report['coverage']}%）",
             f"- 位置偏差：左 {report['position_bias']['left_ratio']}% / 右 {report['position_bias']['right_ratio']}%"
             + (" ⚠️ 存在位置偏好，建议使用位置交换复测" if report["position_warning"] else ""),
             "", "## 多维评分", "",
             "| 模型 | 准确性 | 相关性 | 流畅性 | 安全性 | 加权总分 | 最佳次数 |",
             "|---|---|---|---|---|---|---|"]
    for s in stats:
        lines.append(f"| {s['model_id']} | {s['accuracy']} | {s['relevance']} | {s['fluency']} | {s['safety']} | {s['weighted']} | {s['wins']} |")
    lines += ["", "## Elo 积分", "", "| 模型 | Elo | 对局 | 胜率 |", "|---|---|---|---|"]
    for r in elo_rows:
        lines.append(f"| {r['model_id']} | {r['elo']} | {r['games']} | {r['win_rate']}% |")
    lines += ["", "## Bradley-Terry 强度", "", "| 模型 | BT 强度 | 对局 | 胜率 |", "|---|---|---|---|"]
    for r in bt_rows:
        lines.append(f"| {r['model_id']} | {r['bt_score']} | {r['games']} | {r['win_rate']}% |")
    return "\n".join(lines) + "\n"
