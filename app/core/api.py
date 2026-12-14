"""OpenAI 兼容 API：连接测试、拉取模型列表、流式对话。"""
from __future__ import annotations

import json
from typing import Callable, Iterator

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
                temperature: float = 0.7, timeout: float = 180.0) -> Iterator[dict]:
    """流式调用，依次 yield：
      {"type":"delta","text":...}
      {"type":"done","latency_ms":int,"usage":{...}}
      {"type":"error","error":str}
    """
    import time
    started = time.perf_counter()
    usage: dict = {}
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
                    body = resp.read().decode("utf-8", "ignore")[:400]
                    yield {"type": "error", "error": f"HTTP {resp.status_code}: {body}"}
                    return
                for line in resp.iter_lines():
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
                    if choices:
                        delta = (choices[0].get("delta") or {}).get("content")
                        if delta:
                            yield {"type": "delta", "text": delta}
        yield {"type": "done", "latency_ms": round((time.perf_counter() - started) * 1000), "usage": usage}
    except Exception as e:  # noqa: BLE001
        yield {"type": "error", "error": f"{type(e).__name__}: {e}"}


def estimate_cost(price_in: float, price_out: float, usage: dict) -> float:
    """按每百万 token 单价（元）估算本次调用成本。"""
    return round(
        (usage.get("prompt_tokens") or 0) * price_in / 1_000_000
        + (usage.get("completion_tokens") or 0) * price_out / 1_000_000,
        6,
    )
