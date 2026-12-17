# Prompt Vault

可复制、可复核的中文 AI 工作流库。首批聚焦编码：看懂改动、复现 Bug、最小修复、模型交接和独立验收。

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
| [用生活比喻 + 核心 10 行代码讲解改动](./prompts/coding/explain-changes-with-analogy.md) | coding | 📝 draft | 代码理解、讲解、Diff | AI 改完代码后，快速搞懂改了什么、为什么这样做 | 2026-12-17 |
| [做最小修复，并证明没伤到旁路](./prompts/coding/minimal-fix.md) | coding | 📝 draft | 修复、回归、最小变更 | 已能稳定复现，需要安全修好而不是大改 | 2026-12-17 |
| [先稳定复现，再定位 Bug](./prompts/coding/reproduce-bug.md) | coding | 📝 draft | 排错、复现、日志 | 拿到一条报错，但还不确定触发条件 | 2026-12-17 |
| [换模型接手：从真实进度继续](./prompts/workflow/agent-handoff.md) | workflow | 📝 draft | 接力、交接、恢复 | 额度用完或换窗口，避免下一个 AI 重做 | 2026-12-17 |
| [让另一个 AI 独立验收，不按作者总结打分](./prompts/workflow/independent-acceptance.md) | workflow | 📝 draft | 验收、产品、独立复核 | 实现完成后，查真实体验和回归 | 2026-12-17 |
<!-- PROMPTS:END -->

## 自动收录方式

### 方式一：Issue 表单自动收录（推荐）

1. 打开 **Issues → New issue → 收录新提示词**，填表提交（电脑、手机或平板均可）。本仓库的 Issue 提交后即公开，内部资料请留在私库。
2. 仓库所有者提交后，Actions 会自动生成 `prompts/<分类>/<slug>.md`（初始状态为 `draft`）、校验格式、更新上方索引表，并回复文件链接后关闭 Issue。
3. 外部贡献者提交的 Issue 不会自动写入，待仓库所有者审核并打上 `approved` 标签后触发收录。

### 方式二：手动新增 / 编辑

1. 参考 [TEMPLATE.md](./TEMPLATE.md) 在 `prompts/<分类>/` 下新建英文 kebab-case 命名的 `.md` 文件。
2. 运行下列命令，把索引与提示词一起提交。PR 和主分支推送会校验格式和索引是否一致；Issue 收录时由工作流生成索引。

```sh
python3 scripts/prompt_vault.py validate
python3 scripts/prompt_vault.py sync-readme
python3 -m unittest discover -s tests -v
```

## 提示词评测流程

新条目是 `📝 draft`。用真实运行结果复核后，可标为 `✅ verified`。具体格式见 [评测记录规范](./evals/README.md)。
