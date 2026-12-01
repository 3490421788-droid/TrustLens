# A 定向复验：execution activation proposal validator 严格类型

请固定 B 本轮回传的完整产品 SHA，只复验 A `4d085f8ebb28a6f66e07aab939cec677bf7e7920` 中的 validator 类型混淆问题。原 2,155-byte proposal 内容已通过，不重审、不扩张；execution 继续 `NOT_AUTHORIZED`。

## 复验点

1. 对 JSON 解析结果递归比较，每个节点必须先满足 `type(actual) is type(expected)`，再比较精确字段集合、list 长度/顺序和叶子值。
2. 复跑 A 原六类 bool/int、int/float 探针，并覆盖 runtime、requested activation、production state 和五项 guardrail；即使外层 SHA 按篡改内容重算，也须以 `SCOPE_MISMATCH:TYPE` 拒绝。
3. 确认未知/缺字段、list 长度/顺序、普通值漂移和重复 JSON 字段继续失败关闭。
4. 原 proposal 必须仍为 2,155 bytes、60 LF、0 CR、SHA-256 `cc98321c0e8ca5d5eecb6e54d6638452d5f5f1c92d927bb807ff79f0c34fb768`；backend `FROZEN_ACTIVATION_SHA256` 仍为 `None`。

```powershell
/path/to/anaconda/envs/trustlens/python.exe scripts/validate_claim_type_execution_activation_proposal.py
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_validate_claim_type_execution_activation_proposal.py -q
```

请返回 validator `PASS/CLOSED` 或 `CHANGES_REQUESTED/OPEN`、独立类型漂移探针结果及完整 A 审核 SHA。即使 PASS，也只能下一步另建最终 activation；本轮不得生成最终 activation、运行真实权重或训练。
