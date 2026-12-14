# 贡献指南

感谢你有兴趣为 Model Arena 贡献代码或想法！以下是一些约定，帮助你的贡献被顺利合并。

## 提交 Bug

在 [Issues](../../issues) 中提交 Bug 时，请尽量包含：

- 操作系统版本（Windows 10 / 11）
- 应用版本（或从哪个 commit 构建）
- 复现步骤
- 期望行为 vs 实际行为
- 相关截图或日志

## 提交功能建议

请先检查是否已有相同或类似的 Issue。描述清楚：

- 这个功能解决什么问题
- 预期的交互方式
- （可选）你的初步实现思路

## 开发流程

1. Fork 本仓库
2. 创建特性分支：`git checkout -b feat/你的特性`
3. 提交改动，提交信息遵循 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/)（如 `feat:`、`fix:`、`docs:`）
4. 推送到你的 Fork，发起 Pull Request

## 代码规范

- 使用 Python 3.10+ 语法
- 核心逻辑放在 `app/core/`，且不依赖 Qt，便于测试
- UI 逻辑放在 `app/ui/`
- 新增依赖需同步更新 `requirements.txt`
- 提交前本地跑一遍：`python -m app.main`

## 环境

```bash
pip install -r requirements.txt
python -m app.main
```

## 许可

提交即表示你同意将你的贡献以 [MIT License](LICENSE) 授权。
