# A 宣称类型生产 activation 确认归档

- 被审产品：`c180e3a79fa849fd74695c3fbc0b7d43b5ffd059`
- A 审核：`d9f90e95bcac4fa8e0960b4312fe9998612581a7`
- production activation：`PASS`
- 精确一次两样本真实 smoke：`APPROVED_RESTRICTED_EXACTLY_ONCE`

A 仅批准固定产品、proposal、activation、v3 数据、模型锁、10 个模型成员、有序两样本和 runtime 的一次执行尝试。失败同样消耗授权，不得自动重试；不授权正式训练、正式指标、checkpoint 发布、盲测访问或范围扩张。

执行后必须回传唯一 run ID、时间、命令、退出码、Git 状态、全部冻结身份、环境、样本、实际 forward/backward/step 计数、日志/结构化结果哈希以及三项禁止状态。完整 A 报告位于其独立分支 `a/A-REVIEW-CLAIM-PRODUCTION-ACTIVATION-2026-09-16`。
