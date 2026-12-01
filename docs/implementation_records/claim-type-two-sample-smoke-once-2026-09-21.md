# 宣称类型两样本真实 smoke 唯一尝试执行记录

## 授权与执行

- A 授权审核：`d9f90e95bcac4fa8e0960b4312fe9998612581a7`
- 固定产品：`c180e3a79fa849fd74695c3fbc0b7d43b5ffd059`
- 授权：`APPROVED_RESTRICTED_EXACTLY_ONCE`
- run ID：`claim_type_two_sample_smoke_20260921T115744796077Z`
- UTC：`2026-09-21T11:57:44.796077Z` 至 `2026-09-21T11:57:57.186242Z`
- 尝试次数：1；退出码：1；状态：`FAILED_ATTEMPT_CONSUMED_NO_RETRY`

执行前只读 preflight 验证了干净 Git、proposal、activation、v3 数据、模型锁、MacBERT revision、10 个模型成员、有序样本、runtime、Python/PyTorch/Transformers/CUDA 与单 GPU。preflight 不调用 backend、不加载模型，随后唯一一次执行调用固定入口 `execute_activated_two_sample_smoke`。

## 首个错误和实际阶段

首个错误为 `MacBertBackendError: OWNED_MODEL_STATE_DICT_MISMATCH`。固定 backend 在 `model.load_state_dict(..., strict=False)` 后的 missing/unexpected keys 合同判断失败；抛错位置位于模型迁移 CUDA、分词、optimizer 创建、forward 和 backward 之前。

因此实际审计计数为：model state dict load 1、model to CUDA 0、tokenization 0、forward 0、backward 0、optimizer step 0。没有自动或人工重试；授权已消耗。`blind_material_accessed=false`、`formal_metrics_calculated=false`、`checkpoint_published=false`。

## 冻结身份与私有回传

- proposal SHA-256：`26be6b6e18fd8567665d0c46e6828c3100e93f8e983b6ab7592b2c9f9e85b4d4`
- activation SHA-256：`69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203`
- v3 数据 SHA-256：`3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140`
- 模型锁 SHA-256：`22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c`
- 模型 revision：`a986e004d2a7f2a1c2f5a3edef4e20604a974ed1`
- 样本顺序：`claim_type_draft_01_05`、`claim_type_draft_02_06`
- 私有结果 ZIP：`claim_type_two_sample_smoke_once_2026-09-21.zip`
- ZIP bytes：15,344
- ZIP SHA-256：`81f2ddb27af52a9e352e3b9a5fb85e588ae67590f64de2ac54e7b13dff30f319`
- Drive file ID：`1iEx54cs-ldHsyBKh6r-98XZTskkkP7nm`

Drive 已回读文件名、MIME 与大小一致。ZIP 含 15 个文字成员及 CRC 可读验证，不含数据正文或模型资产；私有数据、模型和原始结果均未进入 Git/Git LFS。

## 当前边界

本记录不修复 backend，也不请求或暗示第二次执行。下一步仅由 A 对本次结果和失败阶段做独立审计；任何进一步诊断性模型加载、重试、训练、正式指标或 checkpoint 都须等待 A 的新明确裁决。
