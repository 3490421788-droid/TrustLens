# A 独立复核：宣称类型两样本 execution activation proposal

请固定 B 本轮回传的完整提交 SHA，只审核 execution activation proposal。backend 产品 `95c61babd8e32a87943d08dd858ee86a08e7c41f` 已由 A `57021937462d894eceda739854d453c0cc5242c7` 确认两项 P1 `PASS/CLOSED`；两样本集合及范围沿用 A `a2acd2ff4d7e64eae79463a44b8fbe94eae90872` 的 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`，均不重审、不扩张。

## 精确 proposal

- 路径：`configs/experiments/claim_type_two_sample_execution_activation.proposal.json`
- 大小：2,155 bytes；UTF-8、60 LF、0 CR
- SHA-256：`cc98321c0e8ca5d5eecb6e54d6638452d5f5f1c92d927bb807ff79f0c34fb768`
- 生产状态仍为 `frozen_activation_sha256=null`、`execution_authorized=false`
- backend 中 `FROZEN_ACTIVATION_SHA256` 仍为 `None`

## 请核对

1. proposal 精确绑定 backend 产品/A 审核、原请求/审核、v3 数据/A 审核、MacBERT revision/锁/许可、两个有序样本及 seed 20260915、CUDA、max_length 128、learning_rate 0.00002、一个 optimizer step。
2. 拟授权只覆盖一次 `supervised_claim_type_training_smoke`；`formal_metrics_enabled=false`、`checkpoint_publication_enabled=false`，不得接触盲测材料。
3. `requested_activation.execution_activation_review_sha=null` 表示仍待本轮 A 裁决，不能直接成为最终 activation；生产门禁和冻结常量无变化，没有执行真实 backend。
4. 独立重跑 validator，并对未知/缺字段、产品/审核/数据/模型/样本/参数漂移、正式指标或 checkpoint 开启、提前填 review SHA、生产状态提前授权和执行事实改写做负向探针，均须拒绝。

```powershell
/path/to/anaconda/envs/trustlens/python.exe scripts/validate_claim_type_execution_activation_proposal.py
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_validate_claim_type_execution_activation_proposal.py tests/test_claim_type_macbert_backend.py -q
```

请返回 proposal `PASS/CHANGES_REQUESTED`、完整 A 审核 SHA和独立负向探针结果。即使 PASS，也只能下一步另建最终 activation 文件和冻结 SHA，再交 A 做生产字节确认；本轮不得运行真实权重或两样本，不得训练、计算指标或写 checkpoint。
