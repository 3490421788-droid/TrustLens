# A 定向复验：已消费 activation 不可重放撤销

请固定独立撤销产品 `2f2151877966d3eae314da55a34d20309aef14b7`，定向复验 A `facfcdfdb6106f199a1bbdb951506efa23e5825d` 提出的消耗后重放 P1。后续文档记录提交不替代该产品 SHA。

## 精确改动

1. `scripts/claim_type_macbert_backend.py` 仅将已消费的 `FROZEN_ACTIVATION_SHA256` 置回 `None`。
2. 旧 proposal/activation 文件字节未修改，SHA 仍为 `26be6b6...b4d4`／`69c4f8dc...f203`。
3. 新回归证明旧 proposal/activation 从唯一执行入口返回 `EXECUTION_ACTIVATION_NOT_FROZEN`，且 proposal/activation 读取、数据、模型和依赖触达全部为 0。
4. validator 回归同步确认生产 execution 为未授权状态。

## 验证命令

```powershell
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py -q
/path/to/anaconda/envs/trustlens/python.exe -m pytest -q
/path/to/anaconda/envs/trustlens/python.exe -m ruff check scripts/claim_type_macbert_backend.py tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py
```

本端结果：专项 91 passed；全仓 1023 passed、1 xfailed、1 个既有 GBK warning；Ruff/format/diff check 通过。

## 请裁决

请返回消耗后不可重放 P1 `PASS/CLOSED` 或 `CHANGES_REQUESTED/OPEN` 及完整 A 审核 SHA。本次只申请撤销门禁复验，不申请真实权重诊断、state dict 修复、新 activation 或第二次 smoke。

本轮未读取真实权重或样本，未初始化 tokenizer/CUDA，未创建 optimizer，未执行 forward/backward/step，未计算指标或写 checkpoint。旧 activation SHA 不得复用。
