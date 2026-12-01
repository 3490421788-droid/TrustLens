# A 审核：Claim type state dict CPU-only diagnostic proposal

请固定产品 `36f74fd9973a7ecfede19b3b2c909b90f13eb49c`。本轮只申请审核 diagnostic 工具、proposal、validator 和合成测试，不申请实际读取真实权重。

## 请核对

1. proposal 2,980 bytes、67 LF、0 CR、SHA `a67c8f6b0f62e1413be9918de44fcad701b914c25190f8eae509ecb4a66faa36`。
2. proposal 绑定工具 10,923 bytes／SHA `3b089e50f8f02035483c975676c529f1fac2bae37cf9a79dac2727ea53b9f572`、模型锁 SHA `22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c` 和十个精确成员。
3. proposal 为 `PROPOSAL_ONLY_NOT_AUTHORIZED`，`execution_authorized=false`、activation=null、CPU、最多一次；没有样本或数据路径。
4. 当前诊断常量为 None；入口在 proposal/activation/锁/模型/依赖访问前返回 `DIAGNOSTIC_EXECUTION_NOT_AUTHORIZED`。
5. 合成比较只输出 missing/unexpected keys、shape/dtype 差异和计数/范围标志，不输出 tensor 值或统计量。
6. 代码不存在 tokenizer、CUDA、optimizer、forward/backward/step、指标或 checkpoint 执行路径；真实权重路径本轮未运行。

## 验证命令

```powershell
/path/to/anaconda/envs/trustlens/python.exe scripts/validate_claim_type_state_dict_diagnostic_proposal.py
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_diagnose_claim_type_model_state.py tests/test_validate_claim_type_state_dict_diagnostic_proposal.py -q
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py tests/test_diagnose_claim_type_model_state.py tests/test_validate_claim_type_state_dict_diagnostic_proposal.py -q
```

本端结果：31 passed；联合 122 passed；全仓 1054 passed、1 xfailed、1 个既有 GBK warning；Ruff/format/diff check 通过。

请返回 proposal/tool `PASS` 或 `CHANGES_REQUESTED`、是否允许下一独立提交制作 diagnostic activation，以及完整 A 审核 SHA。即使 proposal PASS，在 A 明确批准实际读取冻结权重前仍不得运行诊断；旧 activation SHA 不得复用。
