# A 已消费 activation 撤销复验归档

- 被审产品：`2f2151877966d3eae314da55a34d20309aef14b7`
- A 审核：`3de714966f02148773000e364e8f0f6c2c8ac768`
- 消耗后不可重放 P1：`PASS / CLOSED`
- 当前 production execution：`NOT_AUTHORIZED`
- 真实权重诊断／state dict 修复／新 activation／第二次 smoke：`NOT_AUTHORIZED`

A 确认 `FROZEN_ACTIVATION_SHA256=None`，旧 proposal/activation 通过唯一入口返回 `EXECUTION_ACTIVATION_NOT_FROZEN`，proposal/activation、数据、模型和 runtime 触达均为 0。专项 91 passed、全仓 1023 passed/1 xfailed。

下一步只允许准备独立 CPU-only diagnostic proposal 和合成测试。实际读取真实权重前必须重新获得 A 独立批准；旧 activation SHA 永久不得复用。
