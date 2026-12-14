"""内置题库 + 自定义题库（存于 APP_DIR/custom_prompts.json）。"""
from __future__ import annotations

import json

from .store import APP_DIR

BUILTIN_SETS = [
    {
        "id": "reasoning", "name": "逻辑推理", "description": "推理链条与严谨性",
        "prompts": [
            "三个箱子分别装着苹果、橘子、混合水果，标签全部贴错。只允许从一个箱子里摸出一个水果，如何确定所有箱子的内容？请一步步推理。",
            "如果所有的 A 都是 B，有些 B 是 C，那么“有些 A 是 C”一定成立吗？请给出严格论证。",
            "一个房间里有三盏灯，门外有三个开关，只能进房间一次，如何确定每个开关控制哪盏灯？",
            "有 12 个外观相同的小球，其中一个重量不同（不知轻重），用天平称 3 次找出它。给出方案。",
            "两人博弈：桌上有 30 颗石子，轮流取 1-3 颗，取到最后一颗者输。先手有必胜策略吗？",
        ],
    },
    {
        "id": "coding", "name": "代码能力", "description": "算法、调试与工程思维",
        "prompts": [
            "用 Python 写一个函数，判断单链表是否有环，要求 O(1) 空间，并解释原理。",
            "这段代码有什么问题？def avg(nums): return sum(nums)/len(nums)。请列出所有边界情况并给出修复版。",
            "实现一个 LRU 缓存，要求 get 和 put 都是 O(1)，用你擅长的语言。",
            "解释一下 TCP 三次握手为什么不能是两次，用通俗易懂的方式。",
            "写一个正则表达式匹配中国手机号，并解释每个部分。",
        ],
    },
    {
        "id": "chinese", "name": "中文理解与创作", "description": "中文表达与文化理解",
        "prompts": [
            "用鲁迅的文风写一段 200 字的文字，吐槽当代人熬夜玩手机。",
            "“意思意思”和“不好意思”里的“意思”分别是什么意思？老外学中文遇到这类词该怎么理解？",
            "把“落霞与孤鹜齐飞，秋水共长天一色”扩写成一段 150 字的散文。",
            "写一首关于程序员加班的现代诗，不超过 8 行。",
            "用东北话、四川话、粤语分别翻译“今天天气真好，我们出去走走吧”。",
        ],
    },
    {
        "id": "knowledge", "name": "知识与事实", "description": "知识广度与幻觉控制",
        "prompts": [
            "光年是时间单位还是距离单位？它大约等于多少公里？科普一下。",
            "简单介绍量子纠缠，并说明它为什么不能用来超光速通信。",
            "2024 年诺贝尔物理学奖颁给了谁、因为什么贡献？",
            "人体一天大约产生多少升唾液？它有什么作用？",
            "解释一下区块链技术中的“共识机制”，比较 PoW 和 PoS 的优劣。",
        ],
    },
]


def all_sets() -> list[dict]:
    return BUILTIN_SETS + _load_custom()


def _custom_path():
    return APP_DIR / "custom_prompts.json"


def _load_custom() -> list[dict]:
    p = _custom_path()
    if not p.exists():
        return []
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_custom_set(name: str, description: str, prompts: list[str]) -> None:
    sets = _load_custom()
    sets.append({
        "id": f"custom-{len(sets)+1}", "name": name,
        "description": description,
        "prompts": [p for p in prompts if p.strip()],
    })
    APP_DIR.mkdir(parents=True, exist_ok=True)
    _custom_path().write_text(json.dumps(sets, ensure_ascii=False, indent=2), encoding="utf-8")
