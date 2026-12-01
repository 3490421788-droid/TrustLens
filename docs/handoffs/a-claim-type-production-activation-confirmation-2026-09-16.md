# A 生产确认：宣称类型两样本 activation 冻结

请固定独立冻结产品 `c180e3a79fa849fd74695c3fbc0b7d43b5ffd059` 做生产确认。上一轮 A `bcc06581c2cfa492795339eacdea1a4512b3b7a9` 已确认最终 activation 文件 PASS，并批准只写入 SHA；本轮未改变 activation、backend 其他合同、数据、模型、样本或 runtime。

## 请核对

1. `scripts/claim_type_macbert_backend.py` 的唯一生产改动是 `FROZEN_ACTIVATION_SHA256="69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203"`。
2. `configs/experiments/claim_type_two_sample_execution_activation.json` 仍为 1,680 bytes、43 LF、0 CR，SHA 与冻结常量逐字节一致；Git diff 中该文件无变化。
3. 精确 proposal/activation 授权合同通过；任意 activation 字节漂移在数据/模型访问前拒绝。测试只使用合同校验及 fake runtime，不读取真实权重或运行真实两样本。
4. 联合专项 91 passed、全仓 1023 passed／1 xfailed；未训练、未计算指标、未写 checkpoint或接触盲测材料。

```powershell
git diff 1eed7c3d4be1b11b4181128e74efccb150f6e92a..c180e3a79fa849fd74695c3fbc0b7d43b5ffd059 -- scripts/claim_type_macbert_backend.py configs/experiments/claim_type_two_sample_execution_activation.json
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_validate_claim_type_execution_activation.py tests/test_validate_claim_type_execution_activation_proposal.py -q
```

请返回 production activation `PASS/CHANGES_REQUESTED`、是否从该裁决起允许执行精确一次两样本 smoke、执行后的回传要求以及完整 A 审核 SHA。A 明确确认前不得运行真实两样本。
