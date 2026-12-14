# Model Arena 桌面版

> 把同一个问题同时发给多个大模型，**并排对比**，由软件**全程自动分析**（严谨性、完美度、跑题度、权威性）并判定胜负。所有数据保存在本机，不上传任何服务器。

[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](https://github.com)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org)
[![UI](https://img.shields.io/badge/UI-PySide6%20(Qt)-41CD52.svg)](https://doc.qt.io/qtforpython-6/)

一个 **原生 Windows 桌面软件**（Qt / PySide6），可打包为单个免安装的 `ModelArena.exe`。无需浏览器、无需部署服务，双击即用。

---

## 目录

- [为什么做这个](#为什么做这个)
- [核心特性](#核心特性)
- [快速开始](#快速开始)
- [使用教程](#使用教程)
- [自动分析机制详解](#自动分析机制详解)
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
2. **人工打分费时费力** —— 每个回答手动点星、写评语，评测几轮就累了。
3. **缺乏客观维度** —— 「好不好」太笼统，说不清是严谨性差还是跑题了。

Model Arena 的解法：**对战结束后，软件自动调用评委模型，从严谨性 / 完美度 / 跑题度 / 权威性四个维度对每个回答打分，并自动判定谁赢、指出各自的不足点**。全程无需用户手动评分。

---

## 核心特性

- 🧩 **全程自动分析** —— 对战结束后软件自动评测，无需手动打分
- 📐 **四维自动评分** —— 严谨性 / 完美度 / 跑题度 / 权威性，各自 1–5 分
- 🏆 **自动判定胜负** —— 评委模型给出获胜者 + 一句话结论 + 各模型不足点
- 💭 **思考状态显示** —— 模型思考时流式显示「思考中…」与思考内容，完成后自动清空只留正文
- ⚡ **实时性能指标** —— 每秒 token 速率、首字延迟、总耗时，参与综合分析
- 🚨 **错误明确提示** —— 调用失败时在对应对话框内明确显示错误，不再一片空白
- 💰 **成本估算** —— 按 token 用量自动估算每次调用花费
- 🔐 **凭据加密** —— API Key 用 Windows DPAPI 加密（与当前账户绑定），失败回退 Fernet
- 🎨 **毛玻璃 UI** —— 圆角卡片、半透明质感、柔和配色
- 📦 **免安装 exe** —— 单文件打包，含应用图标

---

## 快速开始

### 方式一：直接运行 exe（推荐）

1. 在 [Releases](../../releases) 下载最新版 `ModelArena.exe`
2. 双击运行，**无需安装**、无需 Python 环境
3. 若 Windows SmartScreen 拦截，点击「更多信息 → 仍要运行」（源码见本仓库，可自行校验构建）

> 首次启动后先完成下面的「添加模型」步骤，再发起对战。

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

点击 **「＋ 添加模型」**，弹出两步式弹窗：

1. **第一步**：输入 **调用地址（Base URL）** 与 **API 密钥（API Key）**，点击「获取模型」
2. **第二步**：程序请求 `<调用地址>/models` 列出全部模型，选中一个点击「添加」

添加成功后，主界面直接显示**真实模型名称**（如 `deepseek-chat`）。

> 以 DeepSeek 为例：地址 `https://api.deepseek.com/v1`，获取后列表出现 `deepseek-chat`、`deepseek-reasoner`。
> 任何 **OpenAI 兼容**的服务（通义、Kimi、智谱、SiliconFlow、Ollama 本地模型等）都可接入。

### 2. 发起一场对战

1. 至少添加 2 个模型
2. 输入你的问题（或填写 System Prompt）
3. （可选）选择**评委模型**，用于自动分析；不选则默认用第一个参战模型
4. 点击「开始对战」，所有模型**并发**流式输出

### 3. 等待自动分析

- 对战过程中，每个模型卡片顶部实时显示**每秒 token 速率、首字延迟、总耗时**
- 若模型是推理型（如 DeepSeek-R1），会先显示**思考内容**（斜体灰字），思考完成后自动清空，只留正文
- 两边都跑完后，软件**自动开始分析**：评委模型打分、判定胜负、列出不足点
- 分析结果显示在下方面板，并自动写入排行榜

### 4. 查看排行榜

「自动评测榜」页展示各模型的：严谨性、完美度、跑题度、权威性、加权总分、胜场、胜率、平均速率、平均延迟。

### 5. 导出数据

- **JSON / CSV 数据集**：包含每场对局的 prompt、回答、自动分析结果
- **Markdown 评测报告**：一键生成，可直接贴进博客 / README

---

## 自动分析机制详解

### 评委模型

对战结束后，软件用**评委模型**（可在对战页选择，默认第一个参战模型）自动完成评测。评委收到的指令要求输出严格的 JSON，包含：

| 维度 | 含义 | 权重 |
|---|---|---|
| 严谨性 rigor | 逻辑是否严密、推理有无漏洞、论证是否充分 | 0.35 |
| 完美度 quality | 整体完成质量、表达是否清晰完整 | 0.25 |
| 跑题度 relevance | 是否紧扣问题（5=完全扣题，1=严重跑题） | 0.20 |
| 权威性 authority | 结论是否可信、有无事实依据、是否可能编造 | 0.20 |

加权总分 = Σ(权重 × 维度分)，满分为 5。

### 结论

评委还会输出：
- **获胜者**（A / B / tie）
- **一句话总结**（对比结论）
- **各模型不足点**（逐条列出）

### 鲁棒性

- 评委输出若无法解析为 JSON，软件会**自动降级**为基于客观指标（长度、速率）的启发式估计，保证流程不中断
- 支持解析 `reasoning_content` 思考流（DeepSeek-R1、QwQ 等推理模型的思考过程）

---

## 从源码构建

```bash
# 1. 安装依赖（建议 64 位 Python 3.10–3.12）
pip install -r requirements.txt

# 2. 直接运行
python -m app.main
```

---

## 打包 exe

```bash
python build_exe.py
# 产物：dist/ModelArena.exe（单文件、免安装、含图标）
```

打包使用 PyInstaller，配置见 `build_exe.py`（`--onefile --windowed --icon=app/icon.ico`）。

> 重新生成图标：`python make_icon.py`（需 Pillow）。

---

## 项目架构

```
model-arena/
├── app/
│   ├── main.py                  # 入口：QApplication、主题、应用图标
│   ├── icon.ico / icon.png      # 应用图标
│   ├── core/                    # 与 UI 无关的核心逻辑层
│   │   ├── api.py               # OpenAI 兼容 API（含思考内容解析 + token 速率）
│   │   ├── store.py             # SQLite 持久化 + 凭据加密 + 列迁移
│   │   ├── analyzer.py          # 自动分析引擎（评委模型打分）
│   │   └── scoring.py           # 加权分 + 排行榜聚合 + 报告生成
│   └── ui/                      # 界面层（Qt / PySide6）
│       ├── main_window.py       # 主窗口（对战 / 历史 / 自动评测榜 / 设置）
│       ├── add_model_dialog.py  # 两步式「添加模型」弹窗
│       ├── widgets.py           # 模型卡片、自动分析面板
│       └── theme.py             # 毛玻璃白色主题（QSS）
├── build_exe.py                 # PyInstaller 打包脚本
├── make_icon.py                 # 图标生成脚本
├── requirements.txt
├── LICENSE
├── CONTRIBUTING.md
└── README.md
```

**分层设计**：`core/` 完全不依赖 Qt，可独立单元测试；`ui/` 只负责交互与展示，业务逻辑一律下沉到 `core/`。

---

## 源码模块介绍

### `app/core/api.py` —— OpenAI 兼容 API 封装

- `fetch_models(base_url, api_key)`：调用 `GET {base_url}/models`，兼容 `{"data":[{id}]}` 结构
- `stream_chat(...)`：流式调用，**同时解析正文（content）与思考内容（reasoning_content）**，并统计首字延迟（TTFT）与每秒 token 速率
- `estimate_cost(...)`：按「每百万 token 单价」估算成本

### `app/core/analyzer.py` —— 自动分析引擎

- `analyze_battle(...)`：把多个回答交给评委模型，从四维打分、判定胜负、列出不足点
- `_extract_json()`：稳健地从评委输出中提取 JSON（容忍 markdown 包裹、尾逗号）
- `_default_analysis()`：评委输出不可解析时的启发式兜底

### `app/core/store.py` —— 本地持久化

- **SQLite** 存储：`models`、`battles`、`responses`（含思考内容、速率、TTFT）、`ratings`、`analyses`（自动分析结果）
- **列迁移**：`_migrate()` 幂等补齐老库新增列
- **凭据加密**：Windows DPAPI 优先，Fernet 兜底
- **可重入锁**（RLock）：避免嵌套调用死锁

### `app/ui/widgets.py` —— 复用控件

- `ModelCard`：模型回答卡片，含**思考状态徽标**、实时指标条、思考/正文分离显示、错误提示
- `AnalysisPanel`：自动分析结果展示

### `app/ui/theme.py` —— 毛玻璃主题

白色渐变背景 + 半透明毛玻璃卡片 + 大圆角 + 状态徽标配色。

---

## 数据与隐私

- 所有对战记录、自动分析结果都保存在**本机** `%USERPROFILE%\.model-arena\`
- API Key 加密存储，明文不出本机
- **没有任何网络上报、埋点或遥测**
- 网络请求仅发生在：① 你主动「获取模型」时；② 对战时向模型服务商发送 prompt；③ 自动分析时向评委模型发送回答

---

## 常见问题 FAQ

**Q：为什么获取模型列表失败？**
A：请确认填的是 OpenAI 兼容的 Base URL（以 `/v1` 结尾），且服务提供 `GET /models` 接口。

**Q：自动分析不准确怎么办？**
A：自动分析的准确度取决于评委模型。建议选择能力更强的模型作为评委。

**Q：API Key 安全吗？**
A：使用 Windows DPAPI 加密，与你的 Windows 账户绑定，其他账户或复制到别的机器无法解密。

**Q：会泄露我的 prompt 吗？**
A：发起对战时 prompt 会发送给你填写的模型服务商，自动分析时回答会发送给评委模型。这是调用大模型的必然要求。除此之外，本应用不会把数据发送到任何其他地方。

**Q：支持非 OpenAI 协议的服务吗？**
A：当前仅支持 OpenAI 兼容协议（这是国内主流大模型的实际标准）。如有其他协议需求，欢迎提 Issue。

---

## Roadmap

- [ ] 图形化模型价格编辑与月度成本看板
- [ ] 多个评委模型交叉评测（多数投票）
- [ ] 题目级难度分层与模型能力雷达图
- [ ] 对战结果导出为分享图 / HTML 报告
- [ ] 本地向量检索历史回答
- [ ] 失败用例自动归档为回归测试集

---

## 如何贡献

欢迎任何形式的贡献！请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。

- 提交 Bug 或建议 → [Issues](../../issues)
- 提交代码 → Fork 后发 Pull Request

---

## 许可证

本项目采用 [MIT License](LICENSE)。你可以自由使用、修改、分发，甚至用于商业用途，但需保留版权声明。
