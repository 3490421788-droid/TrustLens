# A 独立复核：私有人脸落库合同与治理 sidecar（2026-09-14）

## 最终裁决 PASS / DONE

A `8a4c4f07c36b008f09974f0cb263414c8439fbe9` 的[最终报告](retest-9595f9e-2026-09-14.md)及[独立日志](validation-log-9595f9e.md)覆盖下方历史状态。两动态 P1 全部关闭，审核 DONE。被审产品精确 SHA 为 `9595f9e22718a2eaa17cc4a4611ffb458523bb7b`；`472e312` 不替代产品基线。A 完整真实正例 40 Case/96 图/31 组通过；正式准入、指标和训练未因此自动放行。

## 最新定向复验覆盖说明

A `355351e7a72a6c80ae1da8b03ed1b2c72695f592` 的[定向报告](retest-0e04f179-2026-09-14.md)是当前审核状态：原静态两 P1 和编码 P2 已关闭，新增动态 TOCTOU、额外载荷两 P1，结论仍 CHANGES_REQUESTED。下方及 `not-passed.csv` 保留原始审阅历史，不当作当前未关闭项；本端修复记录见[最新执行记录](../../implementation_records/face-contract-snapshot-remediation-2026-09-14.md)，修复仍待 A 独立复验。

## 结论

`CHANGES_REQUESTED`。

- 被审基线：`integration/INT-M2-UNIFIED@a23c5b68509ee66cdecfada7d5fc7898b6421d45`
- 审核包：`a_face_dataset_contract_2026-09-14_v1.zip`
- ZIP SHA-256：`e8b1f46721e142f0fbb4d6dc19285c0dafd9de9b0af0f9cd8a4081998a3bd294`
- 范围：新增私有人脸落库合同、治理 sidecar、准备器、校验器和文字交接包。
- 不重审：此前已批准的图片隐私结论与 train split。

正向实物闭环通过：ZIP 85 个成员中 84 个受管载荷与 1 个外层回执一致，CRC、成员集合、路径和哈希通过；40 份源 Case 均能在此前实际审核包中找到精确字节，40 份标准化 Case 的原文、评论、图片角色和引用保持一致，11 个 Case 的历史 metadata 扩展完整移入治理 sidecar。按 96 个冻结图片 SHA-256 从此前已审私有包重建后，正式校验器返回：

```json
{"status":"private_preparation_gates_passed","case_count":40,"image_count":96,"person_group_count":31,"standard_dataset_warnings":[],"formal_new_cases":0,"formal_metric_eligible":false}
```

全部样本继续保持 `indeterminate/weak`、train 已冻结、`prepared_not_formally_admitted`；五项正式指标 readiness 保持 blocked。本轮没有修改正式 Manifest、没有启动训练。

## 阻塞问题

### P1：来源 Case 与图片身份缺少独立冻结锚点

`scripts/validate_private_face_dataset.py` 只把当前 Case 字节与同目录 `governance.json` 中的 `prepared_case_sha256` 比较，再让现有审计读取当前图片。`source_case_sha256`、图片批准身份和回执都没有与独立、不可随包重算的审核索引闭合。

负向探针证明：修改 Case 原文或替换图片后，只要同步重算 Case、Manifest、governance 和 receipt 内部哈希，`inspect()` 仍返回通过。因此包内自洽不能替代此前 A 审核来源的独立批准。

验收条件：

1. 引入独立冻结的批准索引，至少列出 40 份源 Case 精确 SHA-256 与 96 个获批图片 SHA-256；索引不能由待验目录自身生成或自证。
2. 校验器逐项比较源 Case 原始字节、确定性标准化 Case 字节和精确图片哈希集合。
3. 修改源 Case、标准化 Case 或图片后，即使重算全部包内 hash，也必须稳定拒绝并返回明确错误码。

### P1：Manifest 用途许可字段可被扩张

准备器固定写入受限 `license_or_permission`，但校验器没有核对该字段，也没有闭合 `source_url_or_generation_source`、`content_type`、`generator_or_editor`、`data_version` 与完整 `original_asset_sha256` 集合。

负向探针把许可改为 `public_redistribution_and_formal_metrics` 并重算 `receipt.manifest_sha256` 后仍被接受，会把仅限内部、尚未正式准入的人脸数据伪装成可公开或可用于正式指标的数据。

验收条件：

1. 校验器确定性重建完整 Manifest 预期值并逐字段比较，而不是只检查标签、split 和空标注。
2. 任一许可、来源、版本、内容类型或图片哈希集合变化，即使 receipt 同步重算也必须拒绝。
3. 继续强制 `prepared_not_formally_admitted`、`formal_metric_eligible=false`，不得据本包自动扩大用途。

### P2：UTF-8/LF 只在生成端固定，验证端未闭合

把标准化 Case 从 LF 改为 CRLF，并同步重算 `prepared_case_sha256` 与 governance receipt 后，校验器仍接受。这不会改变 JSON 语义，但破坏跨机字节一致性和冻结哈希合同。

验收条件：校验器拒绝 UTF-8 BOM、CRLF 和孤立 CR，并将当前字节与确定性 UTF-8/LF 序列化结果精确比较；增加 Windows 回归测试。

## 独立探针与验证

- 探针：`tests/test_a_face_dataset_contract_review_probes.py`
- 复现结果：4 个负向场景全部稳定证明当前实现会错误接受。
- 验证明细：`validation-log.md`
- 未通过清单：`not-passed.csv`

本结论不否定当前 v1 私有包在本机的正向内容一致性；它指出正式门禁尚不能独立抵御“修改内容后同步重算包内回执”的情况。修复后只需对上述三个边界定向复验，不需要重审已批准的图片隐私和 train split。
