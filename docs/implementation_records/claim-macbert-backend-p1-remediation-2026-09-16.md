# MacBERT backend 两项 P1 整改记录

## 审核输入

A 在 `a2acd2ff4d7e64eae79463a44b8fbe94eae90872` 对产品 `82a82e881be5d1de10efb0951217ff08dad787da` 给出 backend `CHANGES_REQUESTED`；精确两样本集合与声明范围获 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`，不授权执行。

## 整改

1. 删除可接受任意 examples/seed/device/max_length/learning_rate 的公开运行入口。唯一公开执行入口先验证冻结 proposal 完整 SHA 与内容，再验证未来生产 activation 的完整冻结 SHA、精确 schema、批准态、产品/审核 SHA、数据、模型、有序样本和全部运行参数。
2. 生产 `FROZEN_ACTIVATION_SHA256` 当前固定为 `null`；因此任何调用都在读取 proposal、数据、模型或导入依赖之前返回 `EXECUTION_ACTIVATION_NOT_FROZEN`。只有后续独立 activation 流程才能在单独提交中写入 A 批准的精确 registry SHA。
3. proposal 文件固定 UTF-8/LF，工作树和 Git blob 均为 1,375 bytes、41 LF、0 CR、SHA `26be6b6e18fd8567665d0c46e6828c3100e93f8e983b6ab7592b2c9f9e85b4d4`。
4. transformers 只读取运行私有精确快照，并在 tokenizer 加载后、model 加载后、forward 前、forward 后、optimizer step 前和 step 后重复逐成员校验。校验后/tokenizer 前、tokenizer 后/model 前、model 后/forward 前三类替换探针全部在 backward/optimizer 前拒绝。

## 验证

- backend 专项：`34 passed`；相关训练前置联合专项：`75 passed`。
- Python 全仓：`966 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题。
- 总账与冻结库存摘要：12 records、1,395 units、574 source refs、567 unique hashes；机器摘要 current。

实际 execution activation 仍未授权；未加载真实权重、未运行两样本、未训练、未计算指标、未写 checkpoint。
