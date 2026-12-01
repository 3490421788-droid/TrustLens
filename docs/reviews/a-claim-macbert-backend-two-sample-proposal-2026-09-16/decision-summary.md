# A MacBERT backend 与两样本提案复核归档

- 产品：`82a82e881be5d1de10efb0951217ff08dad787da`
- A 审核：`a2acd2ff4d7e64eae79463a44b8fbe94eae90872`
- 两样本集合与声明范围：`APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`
- backend：`CHANGES_REQUESTED`
- execution activation：`NOT_AUTHORIZED`

P1-1：旧公开运行函数未绑定精确 proposal、activation、审核 SHA、样本与运行参数。P1-2：模型路径在预检后被 transformers 重开，第二次校验晚于 backward/optimizer step。实际权重、两样本、指标与 checkpoint 均未执行。
