# Claim type state dict CPU-only diagnostic proposal

## 产品与冻结身份

- 产品 SHA：`36f74fd9973a7ecfede19b3b2c909b90f13eb49c`
- proposal：`configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json`
- proposal：2,980 bytes、67 LF、0 CR、SHA-256 `a67c8f6b0f62e1413be9918de44fcad701b914c25190f8eae509ecb4a66faa36`
- 工具：`scripts/diagnose_claim_type_model_state.py`
- 工具：10,923 bytes、SHA-256 `3b089e50f8f02035483c975676c529f1fac2bae37cf9a79dac2727ea53b9f572`
- 模型锁 SHA-256：`22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c`
- 固定模型成员：10；revision `a986e004d2a7f2a1c2f5a3edef4e20604a974ed1`

proposal 明确 `PROPOSAL_ONLY_NOT_AUTHORIZED`、`execution_authorized=false`、`activation_sha256=null`、CPU、最多一次，并禁止数据/样本、tokenizer、CUDA、optimizer、forward/backward、指标与 checkpoint。

## 工具边界

工具只比较预期模型和 checkpoint 的键、shape、dtype 元数据，输出排序后的 missing keys、unexpected keys、shape/dtype 差异、计数及全 false 的范围标志；不输出 tensor 值或统计量。

未来即使 proposal 获批，实际诊断仍需新的独立 activation。当前 `FROZEN_DIAGNOSTIC_ACTIVATION_SHA256=None`，真实入口在 proposal、activation、模型锁、模型文件或 PyTorch/Transformers 依赖访问前返回 `DIAGNOSTIC_EXECUTION_NOT_AUTHORIZED`。

实际实现固定 `map_location="cpu"`，不导入或初始化 tokenizer，不调用 CUDA，不创建 optimizer，不加载权重进模型，不执行 forward/backward/step。该实现本轮只接受静态审查和合成测试，没有运行真实模型路径。

## 验证

- proposal validator：`VALID_DIAGNOSTIC_PROPOSAL_NOT_AUTHORIZED`；工具/锁/10 成员身份闭合；
- 合成 diagnostic 与 validator：31 passed；
- 与旧 activation/backend 联合：122 passed；
- 全仓：1054 passed、1 xfailed、1 个既有 Windows GBK warning；
- Ruff format/check、Git diff check：通过；
- 私有模型根、真实权重、样本、盲测和 CUDA：均未访问。

本产品不修复 state dict，不创建新 execution activation，也不恢复第二次 smoke。根因继续为 `UNRESOLVED`，直到 A 批准后才可执行一次真实 CPU-only 诊断。
