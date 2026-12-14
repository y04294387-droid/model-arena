"""OpenAI 兼容 API：连接测试、拉取模型列表、流式对话。

流式事件协议（stream_chat 依次 yield）：
    {"type": "reasoning", "text": str}    # 思考内容增量（DeepSeek-R1 / QwQ 等）
    {"type": "delta", "text": str}        # 正文增量
    {"type": "done", "latency_ms": int, "ttft_ms": int|None, "usage": {...},
     "tokens_per_sec": float, "reasoning_tokens_per_sec": float}
    {"type": "error", "error": str}
"""
from __future__ import annotations

import json
import time
from typing import Iterator

import httpx


def fetch_models(base_url: str, api_key: str, timeout: float = 20.0) -> list[str]:
    """调用 GET {base_url}/models，返回模型 ID 列表（按字母排序）。

    兼容常见返回结构：{"data":[{"id":...}, ...]}。
    """
    url = base_url.rstrip("/") + "/models"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    with httpx.Client(timeout=timeout) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        payload = resp.json()
    data = payload.get("data", payload if isinstance(payload, list) else [])
    ids = [m.get("id") for m in data if isinstance(m, dict) and m.get("id")]
    if not ids:
        raise ValueError("接口返回成功，但没有解析到模型列表，请确认这是 OpenAI 兼容接口")
    return sorted(ids)


def stream_chat(base_url: str, api_key: str, model_id: str, messages: list[dict],
                temperature: float = 0.7, timeout: float = 300.0) -> Iterator[dict]:
    """流式调用，同时解析正文（content）与思考内容（reasoning_content）。

    - 记录首 token 时间（TTFT）与总耗时
    - 统计每秒 token 速率（tokens_per_sec）
    - 思考内容与正文分开 yield，UI 据此「思考中 → 正文」切换显示
    """
    started = time.perf_counter()
    first_token_at: float | None = None
    usage: dict = {}
    total_tokens = 0
    total_reasoning_tokens = 0

    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    payload = {
        "model": model_id, "messages": messages,
        "temperature": temperature, "stream": True,
        "stream_options": {"include_usage": True},
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(timeout, connect=15.0)) as client:
            with client.stream("POST", base_url.rstrip("/") + "/chat/completions",
                               json=payload, headers=headers) as resp:
                if resp.status_code != 200:
                    body = resp.read().decode("utf-8", "ignore")[:500]
                    yield {"type": "error", "error": f"HTTP {resp.status_code}: {body}"}
                    return
                for raw in resp.iter_lines():
                    if not raw:
                        continue
                    line = raw.strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("usage"):
                        usage = chunk["usage"]
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    content = delta.get("content") or ""
                    if reasoning:
                        if first_token_at is None:
                            first_token_at = time.perf_counter()
                        total_reasoning_tokens += 1
                        yield {"type": "reasoning", "text": reasoning}
                    if content:
                        if first_token_at is None:
                            first_token_at = time.perf_counter()
                        total_tokens += 1
                        yield {"type": "delta", "text": content}

        elapsed = time.perf_counter() - started
        ttft_ms = round((first_token_at - started) * 1000) if first_token_at else None
        tps = round(total_tokens / elapsed, 2) if elapsed > 0 else 0.0
        rtps = round(total_reasoning_tokens / elapsed, 2) if elapsed > 0 else 0.0
        yield {
            "type": "done",
            "latency_ms": round(elapsed * 1000),
            "ttft_ms": ttft_ms,
            "usage": usage,
            "tokens_per_sec": tps,
            "reasoning_tokens_per_sec": rtps,
        }
    except Exception as e:  # noqa: BLE001
        yield {"type": "error", "error": f"{type(e).__name__}: {e}"}


def estimate_cost(price_in: float, price_out: float, usage: dict) -> float:
    """按每百万 token 单价（元）估算本次调用成本。"""
    return round(
        (usage.get("prompt_tokens") or 0) * price_in / 1_000_000
        + (usage.get("completion_tokens") or 0) * price_out / 1_000_000,
        6,
    )
