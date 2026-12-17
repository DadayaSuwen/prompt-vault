# Prompt Vault

个人收集与归纳的实用提示词库，按场景分目录存放，单条提示词独立成文，配套自动化收录与标准评测流程。

## 分类说明

按需在 `prompts/` 下新建对应目录：

- `prompts/coding/`：编程开发（代码理解、排错、重构、Code Review）
- `prompts/learning/`：学习拆解（概念科普、阅读总结、复盘）
- `prompts/writing/`：写作沟通（润色、文档、消息与邮件）
- `prompts/analysis/`：调研分析（对比评估、决策、信息提炼）
- `prompts/workflow/`：工作流与 Agent（任务拆解、规划、系统指令）
- `prompts/other/`：其他实用提示词

## 提示词索引

<!-- PROMPTS:START -->
| 标题 | 分类 | 状态 | 标签 | 适用场景 | 收录日期 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| [用生活比喻 + 核心 10 行代码讲解改动](./prompts/coding/explain-changes-with-analogy.md) | coding | 📝 draft | 代码理解、费曼类比、AI 编程 | AI 改完代码或读陌生逻辑后快速吃透重点 | 2026-12-17 |
<!-- PROMPTS:END -->

## 自动收录方式

### 方式一：Issue 表单自动收录（推荐）

1. 打开 **Issues → New issue → 收录新提示词**，填表提交（电脑、手机或平板均可）。
2. 仓库所有者提交后，Actions 会自动生成 `prompts/<分类>/<slug>.md`（初始状态为 `draft`）、校验格式、更新上方索引表，并回复文件链接后关闭 Issue。
3. 外部贡献者提交的 Issue 不会自动写入，待仓库所有者审核并打上 `approved` 标签后触发收录。

### 方式二：手动新增 / 编辑

1. 参考 [TEMPLATE.md](./TEMPLATE.md) 在 `prompts/<分类>/` 下新建英文 kebab-case 命名的 `.md` 文件。
2. 提交 PR 会自动跑格式校验；推送到 `main` 分支会自动同步上方索引表。

## 提示词评测流程

新收录的提示词默认为 `📝 draft`，通过标准评测后可晋级为 `✅ verified`（带加权总分）。完整规范、5 维评分量表与手动/自动运行方法见 [evals/README.md](./evals/README.md)。
