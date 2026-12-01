# A 复核清单：MacBERT 真实 backend 与两样本运行提案

请固定 B 最终回传的完整产品 SHA，复核真实 MacBERT backend 候选和两样本运行提案。上一轮 runner/模型锁 PASS 以 A `7847703c3cfe2eab070583c6e5541187e12709ed` 为准，不重复审、不扩张模型许可。

## 本轮允许审核的范围

1. `scripts/claim_type_macbert_backend.py` 是否只离线加载锁定本地模型、构建五标签多标签头并执行单个 optimizer step；是否没有评测、阈值选择、早停、泛化结论或公开 checkpoint。
2. 是否将 v3 完整数据 SHA `3284b267...b140` 与 A 数据审核 SHA `4017c3ce...96b5` 同时绑定；源文件仍保留 `approved_labels=null`、`draft`、`training_authorized=false`，backend 只因外部审核绑定而消费 `proposed_labels`，不改写数据。
3. `configs/experiments/claim_type_two_sample_runtime_smoke.proposal.json` 的两个样本仅以 ID 和文本 SHA 登记，不含正文：
   - `claim_type_draft_01_05@469242bf...191bf`，双标签；
   - `claim_type_draft_02_06@46320523...aa48a0`，全零标签；
   两者来自不同 recipe group，仅用于正/全零张量及反向传播路径冒烟。
4. 提案当前必须保持 `PROPOSED_A_REVIEW_REQUIRED`、`execution_authorized=false`、activation SHA 为 null。请对精确两样本集合与“一次 optimizer step、CUDA、不发布 checkpoint、不算正式指标”的运行范围给出裁决。
5. 请用 fake torch/transformers 或独立负向探针审代码路径；本轮不要求、也不授权实际加载 411 MB 权重或执行训练。

## 请回传

分别给出：真实 backend 工具 `PASS/CHANGES_REQUESTED`、两样本集合与运行范围 `APPROVED_RESTRICTED/CHANGES_REQUESTED`、完整 A 审核 SHA。即使两项通过，仍需 B 生成不可覆盖 activation proposal，再由 A 独立批准 execution activation；批准前不得运行两样本、训练或计算指标。
