# Claim type state dict diagnostic P1 整改

## 审核输入与产品身份

- A 审核：`a/A-REVIEW-CLAIM-STATE-DICT-DIAGNOSTIC-2026-09-22@1aa288f3e7f28ed8b1e40d1dd88976d015bdea56`
- A 裁决：`CHANGES_REQUESTED`
- 整改产品：`3db305757d43b804f6ba63f59f663227bb2b5760`
- 新 proposal：2,980 bytes、67 LF、0 CR、SHA-256 `0a22d417be3ed6b24c6e77a9ab4109a8e6aa32a9d1a8027d99c96f7c9f0b6b0b`
- 新工具：14,649 bytes、396 LF、0 CR、SHA-256 `02eec121d484f75c6b52fc7cbb60e13ab957cbf06ae28daa11e1f5d2b09ceae1`

## P1-1：跨平台 LF 身份

`.gitattributes` 已对 proposal、诊断工具和独立 activation freeze 模块逐文件固定 `text eol=lf`。在新建的 `core.autocrlf=true` Windows 检出中，三者均为 `i/lf w/lf attr/text eol=lf`；proposal/tool 字节与上述 SHA 一致，专项 39 passed。未放宽任何哈希检查，也未要求修改用户全局 Git 配置。

## P1-2：激活状态机与无环冻结

proposal 阶段的 `validate()` 继续要求生产 activation 未冻结；运行阶段改为调用只验证固定 proposal/tool/lock/成员内容的 `validate_frozen_proposal()`，不会因合法 activation 状态自相矛盾。

可变 `FROZEN_DIAGNOSTIC_ACTIVATION_SHA256` 已移到独立 `scripts/claim_type_state_dict_diagnostic_activation.py`。proposal 只绑定稳定诊断工具，未来 activation 绑定已冻结工具 SHA；后续只改独立 freeze pointer，不会改变 proposal 所绑定的工具，也不形成 activation 自哈希循环。当前独立指针仍为 `None`，所以真实入口继续在 proposal、activation、模型和依赖触达前失败关闭。

## 一次尝试持久化消费

工具在读取任何模型字节前，使用 `O_CREAT|O_EXCL` 按 activation SHA 在固定状态目录原子创建消费回执。回执不依赖输出路径；第一次尝试后即使下游失败仍保留，同一 activation 换输出路径会返回 `DIAGNOSTIC_ATTEMPT_ALREADY_CONSUMED`。合成测试覆盖：activated happy path、失败后消费、换输出重放、双线程并发竞争、严格 bool/int/float 类型拒绝、未授权零触达。

这只是工具合同和合成测试，不代表真实 activation 已存在，也不代表真实诊断获准执行。删除或篡改本地运行状态不属于批准流程；生产执行前仍需 A 对精确 activation、freeze 提交和运行环境逐步确认。

## 验证结果与边界

- diagnostic 专项：39 passed；
- 与旧 activation/backend 联合：130 passed；
- Python 全仓：1062 passed、1 xfailed、1 个既有 Windows GBK warning；
- Ruff format/check、Git diff check：通过；
- 新建 Windows autocrlf=true 检出：LF 身份与专项 39 passed；
- 真实权重、样本、tokenizer、CUDA、optimizer、forward/backward/step、指标和 checkpoint：均未触达。

当前仍不得制作 diagnostic activation、读取真实权重、修复 state dict、运行第二次 smoke 或启动训练。下一步仅交 A 对产品 `3db305757d43b804f6ba63f59f663227bb2b5760` 定向复验。
