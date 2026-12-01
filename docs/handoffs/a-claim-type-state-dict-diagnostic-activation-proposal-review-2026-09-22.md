# A 审核：Claim type state dict diagnostic activation proposal

请固定产品 `7fc8063c1292b274f571e5284fd13e81ef8d0900`。前置 A 审核为 `643d9c3039f5a1819e134ca900cbd583d471af98`；本轮只申请审核独立 activation proposal，不申请创建最终/生产 activation，不申请读取真实权重或执行诊断。

## 请核对

1. `configs/experiments/claim_type_state_dict_diagnostic_activation.proposal.json` 为 2,456 bytes、58 LF、0 CR、SHA-256 `5a953cf48f8c58ad43c234d76a4037a7be5a3a3d920bb6e8e257712b55d00561`。
2. proposal 精确绑定已通过整改产品 `3db305757d43b804f6ba63f59f663227bb2b5760`、A 审核 `643d9c...af98`、原 diagnostic proposal/tool/freeze module/model lock 身份。
3. requested activation 仅为未来七字段候选：CPU、最多一次、绑定原 proposal/tool/model lock；没有样本、tokenizer、CUDA、optimizer、forward/backward、指标或 checkpoint 权限。
4. 当前 `activation_file_exists=false`、`frozen_activation_sha256=null`、`execution_authorized=false`、`attempt_consumed=false`；仓库中没有生产 diagnostic activation 文件，freeze 模块仍为 `None`。
5. validator 精确校验 UTF-8/LF、SHA、普通文件、递归字段/类型/值和重复字段，并拒绝已冻结生产状态。
6. Ruff TRY203 备注所在的已通过诊断工具未修改，避免未经授权改变工具 SHA；本轮新 validator/test 自身 Ruff 通过。

## 验证命令

```powershell
/path/to/anaconda/envs/trustlens/python.exe scripts/validate_claim_type_state_dict_diagnostic_activation_proposal.py
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_validate_claim_type_state_dict_diagnostic_activation_proposal.py -q
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py tests/test_diagnose_claim_type_model_state.py tests/test_validate_claim_type_state_dict_diagnostic_proposal.py tests/test_validate_claim_type_state_dict_diagnostic_activation_proposal.py -q
```

本端结果：专项 41 passed；联合 171 passed；全仓 1103 passed、1 xfailed、1 个既有 GBK warning；Ruff/format/diff、Git LFS、总账和摘要均通过。未读取真实权重、未创建 activation、未执行诊断或第二次 smoke。

请返回 proposal/validator 的 `PASS` 或 `CHANGES_REQUESTED`、是否允许下一独立提交只制作最终 diagnostic activation 文件，以及完整 A 审核 SHA。proposal 通过本身不得解释为实际执行授权。
