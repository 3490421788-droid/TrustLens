# 宣称类型两样本最终 execution activation 候选记录

## 批准链

A `63d6c5d5b82c73953add252b9d5ac28f03055f9e` 已固定产品 `f272f1cda8adbdce430bf5594086d9085cd2830d`，确认 execution activation proposal 与严格类型 validator `PASS/CLOSED`。该裁决只允许创建最终 activation 文件并再次交 A 确认，尚不授权执行。

## 最终候选文件

`configs/experiments/claim_type_two_sample_execution_activation.json` 为 1,680 bytes、43 LF、0 CR，SHA-256 `69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203`。文件精确绑定：

- backend 产品 `95c61babd8e32a87943d08dd858ee86a08e7c41f` 与审核 `57021937462d894eceda739854d453c0cc5242c7`；
- 原两样本请求 SHA、proposal-only 审核 SHA及本轮 activation proposal 审核 `63d6c5d5...f9e`；
- v3 数据/A 审核、MacBERT revision/模型锁/许可、有序两样本；
- CUDA、seed 20260915、max_length 128、learning_rate 0.00002、单 optimizer step，正式指标和 checkpoint 发布关闭。

文件内部 `execution_authorized=true` 是等待最终字节确认的候选授权内容；实际 backend `FROZEN_ACTIVATION_SHA256` 仍为 `None`，因此执行入口在读取 proposal、数据、模型或依赖前拒绝。独立 validator 返回 `VALID_FINAL_ACTIVATION_NOT_FROZEN`，并执行严格递归类型、重复字段、字节 SHA、UTF-8/LF、backend 合同兼容性及未冻结状态检查。

本地验证：最终 activation validator 专项 `21 passed`，与 proposal validator/backend 联合 `90 passed`，Python 全仓 `1022 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题。总账保持 12 records、1,395 units、574 source refs、567 unique hashes。

## 边界

未修改 backend 冻结常量，未读取或反序列化真实权重，未运行两样本、forward/backward/optimizer，未训练、计算指标或写 checkpoint。A 最终确认前不得把候选 SHA 写入 `FROZEN_ACTIVATION_SHA256`。
