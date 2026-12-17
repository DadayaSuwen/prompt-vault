# Prompt Vault

个人收集与归纳的实用提示词库，按场景分目录存放，单条提示词独立成文，方便在 GitHub 上直接搜索和一键复制。

## 分类说明

按需在 `prompts/` 下新建对应目录：

- `prompts/coding/`：编程开发（代码理解、排错、重构、Code Review）
- `prompts/learning/`：学习拆解（概念科普、阅读总结、复盘）
- `prompts/writing/`：写作沟通（润色、文档、消息与邮件）
- `prompts/analysis/`：调研分析（对比评估、决策、信息提炼）
- `prompts/workflow/`：工作流与 Agent（任务拆解、规划、系统指令）
- `prompts/other/`：其他实用提示词

## 提示词索引

| 标题 | 分类 | 标签 | 适用场景 | 收录日期 |
| :--- | :--- | :--- | :--- | :--- |
| [用生活比喻 + 核心 10 行代码讲解改动](./prompts/coding/explain-changes-with-analogy.md) | coding | 代码理解、费曼类比、AI 编程 | AI 改完代码或读陌生逻辑后快速吃透重点 | 2026-12-17 |

## 新增一条提示词

1. 参考 [TEMPLATE.md](./TEMPLATE.md) 在 `prompts/<分类>/` 下新建英文 kebab-case 命名的 `.md` 文件。
2. 填写 YAML 头部信息与提示词原文（放进代码块便于 GitHub 一键复制）。
3. 在上方索引表中追加一行记录。
