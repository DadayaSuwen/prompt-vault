# Prompt Vault 评测协议 v2

**不设通用总分。** 同一提示词的价值取决于任务、模型、工具与上下文。仓库统一的是证据格式、同条件比较和晋级门槛。

| 层 | 记录什么 | 不代表什么 |
| --- | --- | --- |
| 使用合同 | 必需能力、可选工具、此次未测范围 | 要求高不等于质量高 |
| 离线对照 | 同材料、同模型和参数下的自然问法 vs. 仓库原文；分别记录断言通过/失败/错误 | 字符串过关不证明语义正确 |
| 稳健与人工复核 | 常规、边界、缺材料、等价改写；每组 A/B 隐去身份、交换顺序、允许平局 | 重复回放不能证明模型稳定 |
| 真实使用 | 实际用过的次数、一次可用、返工次数及原因，按版本留存 | 复制次数不算使用；没有记录标未测 |

## 跑起来

需要 Python 3.10+、Node.js 24 和 npm。实际复用 [Promptfoo 0.128.0](https://github.com/promptfoo/promptfoo/releases/tag/0.128.0) 的提示词模板、字面断言、重复执行和 JSON 报告，作为独立依赖调用；未复制其源码。版本的 [许可证](https://github.com/promptfoo/promptfoo/blob/0.128.0/LICENSE)。CLI 包可预装并用 `--binary` 指定。默认会用 npm 下载固定版本的 CLI，但**不会请求任何付费模型，也不会分享报告**。

```sh
python3 scripts/run_prompt_eval.py code-explanation --repeat 2
python3 scripts/run_prompt_eval.py independent-acceptance --repeat 2
```

上面是 `replay`：人工编写好、坏和可以过断言但仍待人工判断的样例，验证管道是否能报出通过和失败。**回放输出不是模型表现。** 用 `--prepare-only` 可只生成配置，不安装或执行评测框架。

真实运行需显式指定 provider，并在自己的环境设置该服务的 API 密钥；每次调用可能计费。例如下面用 OpenAI Responses provider，`MODEL_ID` 请换成你账户实际可用的 ID。每套 4 用例 × 2 提示词 × 2 次，共 16 个任务请求，不另启模型裁判。

```sh
python3 scripts/run_prompt_eval.py code-explanation --provider openai:responses:MODEL_ID --repeat 2 --settings '{"max_output_tokens":800}'
```

也可使用 Promptfoo 的 `anthropic:messages:模型ID` 或 `google:模型ID`。参数要用对应 provider 支持的字段。仅发送套件里的合成输入和提示词，不会尝试登录网站、读取仓库或运行真实验收工具；要评估那些能力，需要另建隔离用例。

## 读报告、审批和晋级

每次运行写入本地 `.eval-runs/`（Git 忽略），有：
- **manifest.json**：正文/套件/基线指纹、用例版本和运行配置；**raw.json**：Promptfoo 原始结果。
- **summary.json**：按用例列两组通过、失败和执行错误；真实运行可另显示采到的时延和 token，不把未上报当 0。
- **blind-review.json**：只给审查者看材料、判据和随机 A/B；**reveal.json** 由登记方在评完后查看。可安排两个人独立评，再处理分歧。
- **review-record.json**：用真实运行结果填好自动检查，预留人工字段；未填写不能晋级。

人工复核每次输出，按 `reveal.json` 翻回候选，填复核者、各用例的实际复核次数、`human_verdict`（meets / fails）、`critical_failure`、`comparison`（win/tie/loss，以候选为准）和观察证据。失败不能靠平均分抵消；特别检查有没有把「未验」说成通过或误判合法对照。有分歧应保留例子并补判据，不用强行打分。

晋级时将脱敏后的记录保存为 `evals/<分类>/<slug>.json`，手动标 `verified` 后用 `python3 scripts/prompt_vault.py validate` 校验并重建索引。门槛：必须是 `live`，当前正文、基线和套件指纹一致；该套件的全部用例和重复样本均通过候选自动断言且已人工复核，零硬失败。旧版记录不再满足新门槛；正文或套件改动应复测或退回 `draft`。校验只能检查记录是否满足协议，**不认证人工结论或 API 运行真伪**，不要把模拟输出改标签伪装成实测。

真实使用可另写 `evals/USAGE.md` 的表，不进入晋级和全局排名。只交脱敏证据，不提交模型原始返回、内部材料或密钥。若要比较新模板，保留同一套件和配置，不从结果倒推及格线。扩展时参考 [CheckList](https://aclanthology.org/2020.acl-main.442/)、[IFEval](https://arxiv.org/abs/2311.07911) 和 [MT-Bench 裁判偏差研究](https://arxiv.org/abs/2306.05685)。

## 新增一个套件

在 `evals/suites/` 增加 kebab-case JSON：记录适用矩阵、对应 Markdown 文件及占位符、自然问法基线、带稳定 ID 的合成用例、可客观判断的 `must/forbid`、人工 `rubric`、用于管道测试的 `replay`。不要把期望值拼进模型输入。用例、基线或判据变更时提升套件 revision；内容指纹也会绑定结果。初版套件小而公开，只适合回归，不能代表真实场景覆盖或通用排名；迭代时另保留未参与改词的验收样本。
