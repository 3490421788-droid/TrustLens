# 宣称类型两样本 execution activation proposal 记录

## 前置裁决

A `57021937462d894eceda739854d453c0cc5242c7` 已固定产品 `95c61babd8e32a87943d08dd858ee86a08e7c41f`，确认 backend P1-1/P1-2 均 `PASS/CLOSED`。精确两样本及范围仍沿用 `a2acd2ff4d7e64eae79463a44b8fbe94eae90872` 的 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`；实际 execution 仍 `NOT_AUTHORIZED`。

## 本轮 proposal

新增 `configs/experiments/claim_type_two_sample_execution_activation.proposal.json`，精确绑定已通过的 backend 产品/A 审核、原两样本请求及审核、v3 数据及审核、MacBERT revision/锁/许可、有序两个样本和唯一一步 CUDA 运行参数。文件为 2,155 bytes、60 LF、0 CR，SHA-256 `cc98321c0e8ca5d5eecb6e54d6638452d5f5f1c92d927bb807ff79f0c34fb768`。

proposal 的 `requested_activation` 仅描述希望 A 批准的最终 activation 形状；其中 `execution_activation_review_sha=null`，不能作为生产 activation。`production_state` 继续固定 `frozen_activation_sha256=null`、`execution_authorized=false`，全部实际执行、训练、正式指标、checkpoint 和盲测访问事实均为 false。backend 的生产 `FROZEN_ACTIVATION_SHA256` 未修改。

独立 validator 固定完整 proposal SHA 和精确对象，拒绝未知/缺字段、产品或审核 SHA 漂移、数据/模型/样本/运行范围扩张、预填 activation review SHA、生产授权提前开启及五项执行事实漂移；若生产 activation 已冻结，也拒绝继续把该文件称作待审 proposal。

本地验证：proposal validator 专项 `23 passed`，与 backend 联合 `56 passed`，Python 全仓 `988 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题。总账保持 12 records、1,395 units、574 source refs、567 unique hashes。

## 边界

本轮未读取或反序列化真实权重，未运行两样本、forward/backward/optimizer，未训练、计算指标或写 checkpoint。A 若通过本 proposal，仍须另建最终 activation 文件，将 A 的 activation review SHA 写入，并在另一个提交中冻结该文件完整 SHA；在最终 activation 再核对前不得执行。
