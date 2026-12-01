# A 定向复验：Claim type state dict diagnostic 两项 P1

请固定整改产品 `3db305757d43b804f6ba63f59f663227bb2b5760`，并对照上一轮审核 `1aa288f3e7f28ed8b1e40d1dd88976d015bdea56`。本轮只复验 LF 身份、激活状态机、无环冻结与一次尝试消费合同；不申请制作真实 activation，不申请读取真实权重或再次 smoke。

## 请核对

1. 在全新 Windows `core.autocrlf=true` 检出中，proposal、工具和独立 freeze 模块均为 `i/lf w/lf attr/text eol=lf`。
2. proposal 为 2,980 bytes、SHA-256 `0a22d417be3ed6b24c6e77a9ab4109a8e6aa32a9d1a8027d99c96f7c9f0b6b0b`；其绑定工具为 14,649 bytes、SHA-256 `02eec121d484f75c6b52fc7cbb60e13ab957cbf06ae28daa11e1f5d2b09ceae1`。
3. proposal 阶段 `validate()` 仍拒绝已激活状态；运行阶段只调用 `validate_frozen_proposal()` 验证冻结内容，合成 activated happy path 不再触发 `DIAGNOSTIC_EXECUTION_ALREADY_ACTIVATED`。
4. activation freeze pointer 位于独立模块且生产值保持 `None`；proposal 绑定稳定工具，未来 activation 绑定工具 SHA，冻结指针变化不改变工具身份且无循环哈希。
5. 在模型字节读取前，按 activation SHA 原子创建唯一消费回执；下游失败仍消费，相同授权换输出路径或并发重放均拒绝。
6. 当前禁用入口继续零触达；没有真实权重、样本、tokenizer、CUDA、optimizer、forward/backward/step、指标或 checkpoint 访问。

## 复验命令

```powershell
/path/to/anaconda/envs/trustlens/python.exe scripts/validate_claim_type_state_dict_diagnostic_proposal.py
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_diagnose_claim_type_model_state.py tests/test_validate_claim_type_state_dict_diagnostic_proposal.py -q
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py tests/test_diagnose_claim_type_model_state.py tests/test_validate_claim_type_state_dict_diagnostic_proposal.py -q
```

本端结果：专项 39 passed；联合 130 passed；全仓 1062 passed、1 xfailed、1 个既有 GBK warning；Ruff/format/diff check 通过。另在独立 `core.autocrlf=true` Windows 检出中专项 39 passed。

请返回两个 P1、一次尝试消费合同和 proposal/tool 的 `PASS` 或 `CHANGES_REQUESTED`，以及完整 A 审核 SHA。任何真实诊断仍须后续全新 activation proposal、A 独立批准、freeze 提交和生产确认；旧 activation SHA 永久不得复用。
