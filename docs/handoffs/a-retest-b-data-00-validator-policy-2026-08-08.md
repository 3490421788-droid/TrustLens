# A 复验 B-DATA-00 metadata 策略与哈希边界（2026-08-08）

## 复验对象

- B 分支：`b/B-DATA-60`
- 精确提交：`f455e01e7d7dbfa7e5e64fc1a8a858f646670f07`
- 复验范围：全满 mask 正式 metadata 策略门禁；历史哈希与当前冻结哈希边界
- 不在本轮范围：`case_smoke_004`、`case_smoke_012` 的 mask 内容；第二台电脑 `GATE-LFS`

## 复验结果

### 1. 正式 metadata 策略门禁

代码复核确认 `scripts/validate_dataset.py` 已在完整 Case 校验路径调用
`validate_annotation_metadata()`，并对全满 mask 强制执行：

- `annotation_type=global_comparison_mask_v1`；
- `suitable_for` 不得启用 `qualitative_localization`、`pixel_iou`、`pixel_f1`、`training_gold_mask`；
- `not_suitable_for` 必须显式包含上述四项。

新增负向回归覆盖错误 annotation type、错误启用用途和缺失禁用声明；另覆盖
metadata `mask_sha256` 与 PNG 不一致。代码路径和测试断言符合交接验收条件。

### 2. 历史/当前哈希边界

复核确认实施记录已将 `453bebb` 明确标为“历史快照（已被替代）”，并单独给出
2026-08-07 当前整改快照。当前唯一冻结值为：

- Manifest：`18bda86c88fbb597f688f1ee57511195deb486af288c40afa0198d887c0040b3`
- Review queue：`02c7fd467a37edbd5c16d51395a05d08b8a2a174627b58159e715db325909989`
- Contact sheet：`f257a729c657592247f38063f4feb7f5222f6dfc04252dcbf71350dd5c8af07b`
- Submission ZIP：`42b0f728e76ef5c586e6e296a6761083f6437d68823a61e3d8d1216e076c96d5`

未发现将历史值继续标为当前冻结值的歧义。

## 跨机复验与结论

随后在成员 A 电脑的独立临时克隆中检出 B 冻结提交
`b/B-DATA-60@f455e01e7d7dbfa7e5e64fc1a8a858f646670f07`，完成门禁范围 37 个 LFS
文件的非指针检查和逐文件 SHA-256/OID 对照：37/37 存在、0 个指针文本、0 个
SHA 不一致。完整数据校验结果为 12 Case、24 图片、12 掩码，0 errors、0 warnings。
提交包重建结果为 12 个样本、61 个文件，ZIP SHA-256 为
`42b0f728e76ef5c586e6e296a6761083f6437d68823a61e3d8d1216e076c96d5`。

五个不属于本次 37 文件门禁范围的 DATA-60 扩展源素材对象不影响 B-DATA-00 的
12 Case 提交包验收。

**结论：`PASS`。** 两项整改和跨机门禁均已完成，`B-DATA-00` 可更新为 `DONE`。

本记录未创建 PR、未合并 `main`、未修改 B 分支。
