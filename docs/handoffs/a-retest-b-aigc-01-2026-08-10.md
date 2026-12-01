# B → A：B-AIGC-01 三个 P1 定向复验请求

## 冻结对象

- A 审查：`a/A-REVIEW-B-AIGC-01@942be862a55330f1f3c52b098687f97cbb4f71d6`
- B 分支：`b/B-AIGC-01`
- 修复提交：以本文件所在完整提交 SHA 为准
- 状态：`REVIEW`，等待 A 定向复验

## P1-1 联合事务

- Adapter 使用内存 raw SHA-256 先构造 Evidence 并完成上下文校验，再发布 Artifact；发布后复核失败由目录事务恢复旧 Artifact。
- 两个 CLI 在模型加载前同时 claim Evidence、可选 runtime 和 Artifact 目录；三目标使用同 transaction token 的固定 `.publishing.claim`。
- 活动 claim 对普通和 overwrite 请求均排他；任一 Evidence/runtime 写入或 replace 失败会回滚本事务并逐字节恢复旧三目标。
- Adapter 在 CLI 内固定 `allow_artifact_overwrite=False`，旧对象只由外层联合事务管理。

## P1-2 raw/Evidence 闭合

- CO-SPY 严格要求 `co_spy_progan_raw_v1` 的四个固定字段，并逐项比对 fusion logit、raw sigmoid 和两个 branch logits。
- AIDE 升级为 `aide_raw_v2`，显式登记 `class_order=[real,fake]`，严格比对两个 logits、两个 softmax、有限性、范围与和为一。
- schema、字段集合、数组长度、数值或 Result 对照任一不一致均以 `MODEL_OUTPUT_INVALID` 在发布前拒绝。

## P1-3 模型身份

- CO-SPY CLIP 只允许并校验 `config.json`、`model.safetensors`、`preprocessor_config.json` 三个实际文件；每项冻结大小和 SHA-256，新增/缺失/篡改均拒绝（下载器 `.cache` 元数据不参与模型加载，明确忽略）。
- AIDE 不登记和加载多余的 4.80GB OpenCLIP 预训练文件：worker 明确以 `pretrained=None` 只构造 `convnext_xxlarge` 架构，随后由已冻结 SHA-256 的完整 AIDE checkpoint `strict=True` 恢复全部 state_dict；主进程和 worker 均强制 Hugging Face/Transformers 离线。
- `model_revision` 与 health check 显式包含上述 OpenCLIP architecture-only/strict-checkpoint 策略。

## B 侧门禁

```text
Adapter 专项：53 passed
Python 全仓：250 passed
变更文件 Ruff check：PASS
变更文件 Ruff format --check：PASS
git diff --check：PASS
CO-SPY 真实 GPU CLI：PASS
AIDE 强制离线真实 GPU CLI：PASS
联合事务残留：0 claim / 0 tmp / 0 bak
```

真实 `case_smoke_001/img_after`：

| 路径 | raw_score | risk_score | raw JSON SHA-256 |
|---|---:|---:|---|
| CO-SPY | `5.9434075355529785` | `0.9973837733268738` | `5decb47607de7591b211f0cfa4ba12d102e9ece936186611b77665932bd1e2ec` |
| AIDE | `0.5293917059898376` | `0.7632636427879333` | `ae39b101406f3a2cf3555412e781e438de4533fec52beb1e26f98485dd439215` |

AIDE raw 哈希变化仅来自合同升级为 v2 并新增固定 `class_order`；模型 logits 与 raw softmax 和原冻结运行完全一致。

请 A 只针对三个 P1 定向复验；首轮已通过范围无需重开。模型权重、私有环境和运行 Artifact 均未进入 Git。本轮不创建 PR、不合并 `main`。

## 2026-08-10 post-commit 定向整改

A 在 `a/A-REVIEW-B-AIGC-01@014fe007c75f97dd1e08182424593cb461f189de` 已确认 raw/Evidence 闭合、模型身份和联合事务主体通过。本轮只修复备份清理失败窗口：

- 新 Evidence、runtime、Artifact 全部进入正式路径并完成最终 claim 所有权校验后，原子发布同 transaction token 的持久化 commit journal；journal 成功发布是明确提交点，失败则恢复旧三目标；
- 提交点后的 claim 释放和旧备份删除都属于 post-commit 清理债务；任一位置失败只记录 warning，不再把已经成功提交的正式结果报告为失败；
- 下一次同目标请求只会接管带有效 commit journal、相同 transaction token 且 journal 位于本次目标父目录集合内的遗留 claim；普通活动 claim 仍以 `PUBLICATION_IN_PROGRESS` 拒绝；
- 下一次同目标请求取得排他 claim 后、模型启动前，先清理格式严格匹配的旧事务备份；若正式目标缺失则以 `PUBLICATION_RECOVERY_REQUIRED` 拒绝自动清理，避免删除唯一恢复副本；
- 已覆盖第一个、中间、最后一个备份清理失败，以及故障解除后 overwrite 重试自动收口、零 claim/tmp/bak 残留。

已覆盖第一个、中间、最后一个 claim 释放失败，下一次请求在模型启动前的安全收口，以及提交点写入失败的完整回滚。最终门禁：Adapter 专项 `60 passed`，Python 全仓 `257 passed`，变更文件 Ruff check/format 与 `git diff --check` 均通过。此前已通过的真实 GPU 输出、raw/Evidence 闭合和模型身份范围未重开。
