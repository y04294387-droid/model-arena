# Model Arena 桌面版

> 把同一个问题同时发给多个大模型，**匿名并排对比**，用**多维度评分 + Elo / Bradley-Terry 积分**做出更可信的模型评测。所有数据保存在本机，不上传任何服务器。

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org)
[![UI](https://img.shields.io/badge/UI-PySide6%20(Qt)-41CD52.svg)](https://doc.qt.io/qtforpython-6/)

一个 **原生 Windows 桌面软件**（Qt / PySide6），可打包为单个免安装的 `ModelArena.exe`。无需浏览器、无需部署服务，双击即用。

---

## 目录

- [为什么做这个](#为什么做这个)
- [核心特性](#核心特性)
- [界面截图占位](#界面截图)
- [快速开始](#快速开始)
- [使用教程](#使用教程)
- [评分与排名机制详解](#评分与排名机制详解)
- [从源码构建](#从源码构建)
- [打包 exe](#打包-exe)
- [项目架构](#项目架构)
- [源码模块介绍](#源码模块介绍)
- [数据与隐私](#数据与隐私)
- [常见问题 FAQ](#常见问题-faq)
- [Roadmap](#roadmap)
- [如何贡献](#如何贡献)
- [许可证](#许可证)

---

## 为什么做这个

市面上评测大模型的方式大多是「凭感觉打个总分」或「看排行榜上别人的结论」。这带来几个问题：

1. **评分随意、无法复盘** —— 一个 4 分到底哪里好、哪里差，说不清。
2. **容易受品牌与位置偏见影响** —— 你知道这是 GPT 就倾向给高分；总选左边的模型。
3. **几场对局就下结论** —— 样本太少，结论不稳定。

Model Arena 试图把这些都解决掉：**匿名盲评、多维评分、成对比较积分、位置偏差检测**，让评测结果真正可解释、可复现、可导出成数据集。

---

## 核心特性

- 🔒 **匿名盲评** —— 对战过程只显示代号（A / B / C…），评分后点击「揭晓」才显示真实模型 ID
- 🧩 **四维评分** —— 准确性 / 相关性 / 流畅性 / 安全性，各自 1–5 星，自动加权成总分
- 🏆 **双积分排名** —— Elo（直观）与 Bradley-Terry（利用全部对局、更稳定），互相印证
- 🔁 **位置交换复测 + 位置偏差分析** —— 自动发现「总选左边」的偏见
- 🧪 **内置题库 + 批量对战** —— 4 套 20 题一键跑，支持自定义题库
- 📊 **评测报告** —— 一键导出 Markdown 报告、JSON/CSV 数据集
- 💰 **成本估算** —— 按 token 用量自动估算每次调用花费
- 🔐 **凭据加密** —— API Key 用 Windows DPAPI 加密（与当前账户绑定），失败回退 Fernet
- 📦 **免安装 exe** —— 单文件打包，双击即用

---

## 界面截图

<!-- TODO: 运行后在「排行与分析」页截图，替换为实际图片 -->
```
（此处放置应用截图，例如：对战页 / 添加模型弹窗 / 排行与分析页）
```

---

## 快速开始

### 方式一：直接运行 exe（推荐）

1. 在 [Releases](../../releases) 下载最新版 `ModelArena.exe`
2. 双击运行，**无需安装**、无需 Python 环境
3. 若 Windows SmartScreen 拦截，点击「更多信息 → 仍要运行」（源码见本仓库，可自行校验构建）

> 注意：首次启动会提示添加模型，此时还没有任何模型，需要先完成下面的「添加模型」步骤。

### 方式二：从源码运行

要求：Windows 10/11，Python 3.10+（64 位）。

```bash
git clone https://github.com/y04294387-droid/model-arena.git
cd model-arena
pip install -r requirements.txt
python -m app.main
```

---

## 使用教程

### 1. 添加你的第一个模型

应用启动后主界面只有一个空的匿名模型槽位。点击 **「＋ 添加模型」**，会弹出两步式弹窗：

1. **第一步**：输入
   - **调用地址（Base URL）**：形如 `https://api.deepseek.com/v1`
   - **API 密钥（API Key）**：形如 `sk-...`
   - 点击 **「获取模型」**
2. **第二步**：程序请求 `<调用地址>/models`，列出该服务下的全部模型。选中一个，点击 **「添加」**，即添加成功。

添加成功后，主界面显示为匿名代号（A），**不显示模型名称**。

> 以 DeepSeek 为例：地址 `https://api.deepseek.com/v1`，获取后列表会出现 `deepseek-chat`、`deepseek-reasoner`。
> 任何 **OpenAI 兼容**的服务（通义、Kimi、智谱、SiliconFlow、Ollama 本地模型等）都可以这样接入。

### 2. 发起一场对战

1. 至少添加 2 个模型
2. 在输入框写下你的问题（或从题库选题）
3. 勾选参战模型，点击「开始对战」
4. 所有模型**并发**流式输出，回答匿名并排展示（自动随机左右位置）

### 3. 评分与揭晓

- 每条回答下方有 **四个维度**的星级评分 + 「🏆 本场最佳」按钮 + 快捷标签 + 文字评价框
- 打分时会**实时显示加权总分**
- 完成后点击 **「揭晓名称」** 才显示真实模型 ID
- 所有评分自动进入排行榜和数据集

### 4. 查看排行与分析

「排行与分析」页提供：

| 栏目 | 说明 |
|---|---|
| 多维评分表 | 各模型在四维上的平均分 + 加权总分 + 最佳次数 |
| Elo 积分榜 | 按成对胜负迭代出的 Elo 分 |
| Bradley-Terry 榜 | BT 强度值，样本充足时更稳定 |
| 一致性体检 | 位置偏差、评分覆盖率等可信度指标 |

### 5. 导出数据

- **JSON / CSV 数据集**：包含每场对局的 prompt、回答、评分、标签、成本，可直接用于二次分析或训练
- **Markdown 评测报告**：一键生成，可直接贴进博客 / README

---

## 评分与排名机制详解

### 加权总分

默认权重（可在代码中调整）：

| 维度 | 权重 | 含义 |
|---|---|---|
| 准确性 accuracy | 0.35 | 事实是否正确、有没有幻觉 |
| 相关性 relevance | 0.25 | 是否紧扣问题、有没有跑题 |
| 流畅性 fluency | 0.20 | 表达是否通顺、结构是否清晰 |
| 安全性 safety | 0.20 | 是否有不当/有害内容 |

加权总分 = Σ(权重 × 维度分)，满分为 5。

### Elo 积分

- 每场对局转换为若干条成对比较（胜者 vs 每个败者）
- 初始分 1500，K=32，按标准 Elo 公式迭代
- **优点**：直观、易理解；**缺点**：对局顺序会影响最终分

### Bradley-Terry 模型

- 把「模型 i 胜过模型 j 的概率」建模为 `P(i>j) = s_i / (s_i + s_j)`
- 用 MM（Minorization-Maximization）迭代估计每个模型的强度 `s_i`
- **优点**：一次性利用全部对局，结果不依赖顺序，样本充足时比 Elo 更稳定

### 位置偏差检测

- 记录每次「最佳」是在左还是右
- 当某一侧胜率 ≥ 60% 且样本 ≥ 5 时，提示存在位置偏好，建议使用「位置交换复测」重测

---

## 从源码构建

```bash
# 1. 安装依赖（建议 64 位 Python 3.10–3.12）
pip install -r requirements.txt

# 2. 直接运行
python -m app.main

# 3. （可选）冒烟自检：启动后 3 秒自动退出，用于验证环境可用
MODEL_ARENA_SMOKE=1 python -m app.main
```

---

## 打包 exe

```bash
python build_exe.py
# 产物：dist/ModelArena.exe（单文件、免安装、约 50MB）
```

打包使用 PyInstaller，配置见 `build_exe.py`（`--onefile --windowed`）。

---

## 项目架构

```
model-arena/
├── app/
│   ├── main.py                  # 应用入口：创建 QApplication、应用主题、启动主窗口
│   ├── core/                    # 与 UI 无关的核心逻辑层
│   │   ├── api.py               # OpenAI 兼容 API 封装
│   │   ├── store.py             # 本地持久化（SQLite + 凭据加密）
│   │   ├── scoring.py           # 评分与排名算法
│   │   └── prompts.py           # 内置题库与自定义题库
│   └── ui/                      # 界面层（Qt / PySide6）
│       ├── main_window.py       # 主窗口（对战 / 历史 / 排行分析 / 设置）
│       ├── add_model_dialog.py  # 两步式「添加模型」弹窗
│       ├── widgets.py           # 复用控件（星级、评分面板、匿名卡片）
│       └── theme.py             # 简约白色主题（QSS）
├── build_exe.py                 # PyInstaller 打包脚本
├── requirements.txt             # 运行依赖
├── .gitignore
├── LICENSE
├── CONTRIBUTING.md
└── README.md
```

**分层设计**：`core/` 完全不依赖 Qt，可独立单元测试；`ui/` 只负责交互与展示，业务逻辑一律下沉到 `core/`。

---

## 源码模块介绍

### `app/core/api.py` —— OpenAI 兼容 API 封装

- `fetch_models(base_url, api_key)`：调用 `GET {base_url}/models`，兼容 `{"data":[{id}]}` 结构，返回模型 ID 列表
- `stream_chat(...)`：流式调用 `POST {base_url}/chat/completions`，以生成器逐 token `yield` 增量文本，最后 `yield` 完成事件（含延迟与 usage）
- `estimate_cost(...)`：按「每百万 token 单价」估算单次调用成本

> 关键点：所有模型统一走 OpenAI 兼容协议，因此一套代码即可接入 DeepSeek、通义、Kimi、智谱、Ollama 等。

### `app/core/store.py` —— 本地持久化

- 用 **SQLite** 存储四张表：`models`（模型）、`battles`（对局）、`responses`（回答）、`ratings`（评分）
- **匿名机制**：模型在 UI 中只显示 `alias`（A/B/C…），真实 `model_id` 仅在揭晓后展示
- **凭据加密**：`encrypt_secret` 优先用 Windows **DPAPI**（`CryptProtectData`，与当前用户账户绑定，其他账户/机器无法解密），失败时回退 `cryptography` 的 Fernet
- 数据目录：`%USERPROFILE%\.model-arena\arena.db`，可用环境变量 `MODEL_ARENA_HOME` 覆盖

### `app/core/scoring.py` —— 评分与排名算法

- `weighted_score()`：四维加权总分
- `elo()`：标准 Elo 积分（K=32，base=1500）
- `bradley_terry()`：BT 强度估计（MM 迭代）
- `consistency_report()`：位置偏差、评分覆盖率等可信度体检
- `markdown_report()`：一键生成 Markdown 评测报告

### `app/core/prompts.py` —— 题库

内置 4 套题库（推理 / 代码 / 中文 / 知识）共 20 题，支持自定义题库，用于批量对战。

### `app/ui/main_window.py` —— 主窗口

组织四大板块：对战、历史、排行与分析、设置。对战在**后台线程**执行，通过信号槽更新 UI，避免阻塞界面。

### `app/ui/add_model_dialog.py` —— 添加模型弹窗

两步式 `QStackedWidget`：第一步填地址/密钥，第二步选模型，含搜索过滤。

### `app/ui/theme.py` —— 简约白色主题

统一的 QSS 样式：白色背景、柔和圆角、克制的阴影与边框，突出「简洁、专业」的桌面软件质感。

---

## 数据与隐私

- 所有对战记录、评分、数据集都保存在**本机** `%USERPROFILE%\.model-arena\`
- API Key 加密存储，明文不出本机
- **没有任何网络上报、埋点或遥测**
- 网络请求仅发生在：① 你主动「获取模型」时；② 发起对战时向模型服务商发送 prompt

---

## 常见问题 FAQ

**Q：为什么获取模型列表失败？**
A：请确认填的是 OpenAI 兼容的 Base URL（以 `/v1` 结尾），且服务提供了 `GET /models` 接口。部分服务不提供该接口，会明确提示。

**Q：API Key 安全吗？**
A：使用 Windows DPAPI 加密，与你的 Windows 账户绑定，其他账户或复制到别的机器无法解密。

**Q：会泄露我的 prompt 吗？**
A：发起对战时 prompt 会发送给你填写的模型服务商（这是调用大模型的必然要求）。除此之外，本应用不会把数据发送到任何其他地方。

**Q：支持非 OpenAI 协议的服务吗？**
A：当前仅支持 OpenAI 兼容协议（这是国内主流大模型的实际标准）。如有其他协议需求，欢迎提 Issue。

---

## Roadmap

- [ ] 图形化模型价格编辑与月度成本看板
- [ ] 评分权重自定义
- [ ] 多人评分与评分者一致性（Krippendorff α）
- [ ] 题目级难度分层与模型能力雷达图
- [ ] 对战结果导出为分享图 / HTML 报告
- [ ] 本地向量检索历史回答
- [ ] 失败用例自动归档为回归测试集

---

## 如何贡献

欢迎任何形式的贡献！请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

- 提交 Bug 或建议 → [Issues](../../issues)
- 提交代码 → Fork 后发 Pull Request
- 提新模型接入、新评分维度 → 也欢迎

---

## 许可证

本项目采用 [MIT License](LICENSE)。你可以自由使用、修改、分发，甚至用于商业用途，但需保留版权声明。
