# A MacBERT backend P1 定向复验归档

- 被审产品：`810687dc4b337de7328511607c6ead974d6d495a`
- A 审核：`ce4725150084157552c10b1808d28f122c407a81`
- P1-1 activation／精确请求绑定：`PASS/CLOSED`
- P1-2 模型加载 TOCTOU：`CHANGES_REQUESTED/OPEN`
- execution：`NOT_AUTHORIZED`

A 的独立临时“替换—读取—恢复”探针证明：旧实现虽在七个边界重复校验路径，tokenizer/model 仍能在校验间隙读到篡改字节；攻击者在下一次路径复核前恢复原文件后，流程继续到 forward、backward 和 optimizer step。因此重复校验可变路径不能形成不可变加载边界。

本裁决不改变精确两样本集合的 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`，不授权加载真实权重、执行两样本、训练、计算指标或写 checkpoint。
