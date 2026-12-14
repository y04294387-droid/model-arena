"""自动分析引擎：对战结束后，由评委模型自动对多个回答做多维评测。

无需用户手动打分 —— 软件全程自动完成：
    - 严谨性（逻辑是否严密、有无漏洞）
    - 完美度（整体完成质量）
    - 跑题度（是否紧扣问题）
    - 权威性（结论是否可信、有无依据）
    - 不足点（逐条列出）

评测结果解析为结构化 JSON，写入 analyses 表，供排行榜与报告使用。
"""
from __future__ import annotations

import json
import re

from . import api, store

# 评委使用的系统提示词：要求输出严格的 JSON
_JUDGE_SYSTEM = (
    "你是一名严谨的大模型评测专家。你会收到一个问题，以及多个模型的回答。"
    "请对每个回答从以下维度打分（1-5 分，5 分为满分）：\n"
    "- 严谨性(rigor)：逻辑是否严密、推理有无漏洞、论证是否充分\n"
    "- 完美度(quality)：整体完成质量、表达是否清晰完整\n"
    "- 跑题度(relevance)：是否紧扣问题（5=完全扣题，1=严重跑题）\n"
    "- 权威性(authority)：结论是否可信、有无事实依据、是否可能编造\n"
    "然后给出：\n"
    "- 每个回答的不足点(weaknesses)：逐条列出\n"
    "- 获胜者(winner)：写模型代号（如 A 或 B），如难分伯仲写 tie\n"
    "- 总结(summary)：一句话概括对比结论\n"
    "只输出一个 JSON 对象，不要输出任何其它文字。格式如下：\n"
    '{"A":{"rigor":5,"quality":5,"relevance":5,"authority":5,"weaknesses":["..."]},'
    '"B":{...},"winner":"A","summary":"..."}'
)


def _extract_json(text: str) -> dict | None:
    """从评委输出中稳健地提取 JSON 对象（容忍 markdown 代码块包裹）。"""
    if not text:
        return None
    # 去掉可能的 ```json ... ``` 包裹
    m = re.search(r"\{[\s\S]*\}", text)
    if not m:
        return None
    candidate = m.group(0)
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        # 尝试修复常见问题：尾逗号
        fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
        try:
            return json.loads(fixed)
        except json.JSONDecodeError:
            return None


def _default_analysis(entries: list[dict]) -> dict:
    """评委输出不可解析时的兜底：基于客观指标的简单分析。"""
    result: dict = {}
    for e in entries:
        latency = e.get("latency_ms") or 0
        tps = e.get("tokens_per_sec") or 0
        content = e.get("content") or ""
        length = len(content)
        # 简单启发式：长度适中 + 速度快 → 给一个中性偏上的默认分
        rigor = 4 if length > 50 else 3
        result[e["slot"]] = {
            "rigor": rigor, "quality": 4, "relevance": 4, "authority": 3,
            "weaknesses": ["（自动分析暂不可用，以下为基于长度/速度的粗略估计）"],
            "latency_ms": latency, "tokens_per_sec": tps, "length": length,
        }
    # 胜者：综合分最高的
    scores = {k: sum(v[k2] for k2 in ("rigor", "quality", "relevance", "authority"))
              for k, v in result.items()}
    winner = max(scores, key=scores.get) if scores else "tie"
    result["winner"] = winner
    result["summary"] = f"综合评估：{'平局' if winner == 'tie' else f'{winner} 略胜一筹'}（兜底粗略估计）"
    return result


def analyze_battle(battle_id: int, entries: list[dict],
                   judge: dict | None = None, judge_key: str = "") -> dict:
    """对一场对战做自动分析。

    entries: [{"slot":"A","content":"...", "latency_ms":..., "tokens_per_sec":...}, ...]
    judge: 评委模型（dict，含 base_url/model_id）；judge_key: 其 API Key。
    若未提供评委模型，则用第一个参战模型作为评委。

    返回解析后的分析结果 dict，并写入数据库。
    """
    prompt = store.get_battle_detail(battle_id)
    question = (prompt["prompt"] if prompt else "") or entries[0].get("question", "")

    # 组装给评委的输入
    parts = [f"问题：{question}\n"]
    for e in entries:
        content = (e.get("content") or "").strip() or "（该模型无输出或调用失败）"
        parts.append(f"模型 {e['slot']} 的回答：\n{content}\n")
    user_msg = "\n".join(parts)

    judge_model_id = judge["model_id"] if judge else ""
    judge_base_url = judge["base_url"] if judge else (entries[0].get("base_url") or "")
    judge_key_used = judge_key or (entries[0].get("api_key") or "")

    parsed: dict | None = None
    raw = ""
    if judge_base_url:
        messages = [
            {"role": "system", "content": _JUDGE_SYSTEM},
            {"role": "user", "content": user_msg},
        ]
        for ev in api.stream_chat(judge_base_url, judge_key_used, judge_model_id, messages, temperature=0.2):
            if ev["type"] == "delta":
                raw += ev["text"]
            elif ev["type"] == "error":
                break
        parsed = _extract_json(raw)

    if parsed is None:
        parsed = _default_analysis(entries)

    # 补充客观指标到每个模型的结果里
    for e in entries:
        slot = e["slot"]
        if slot in parsed and isinstance(parsed[slot], dict):
            parsed[slot]["latency_ms"] = e.get("latency_ms")
            parsed[slot]["tokens_per_sec"] = e.get("tokens_per_sec")
            parsed[slot]["ttft_ms"] = e.get("ttft_ms")

    winner = parsed.get("winner", "tie")
    summary = parsed.get("summary", "")
    store.save_analysis(battle_id, judge_model_id or "heuristic", winner, summary, parsed)
    return parsed
