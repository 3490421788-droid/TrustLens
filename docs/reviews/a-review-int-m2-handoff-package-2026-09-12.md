# A 独立审阅 INT-M2 真实 Run 交接包（2026-09-12）

## 结论

- 文件：`int_m2_a_handoff_run_2d366bd28a0a46658edb27521f28fc8c_2026-09-12.zip`
- 预期与实测大小：10,835,688 字节
- 预期与实测 SHA-256：`e106981eaedfd1edbfab25ed557c7d52abe8c981aeb1b058f0c0039527289c8a`
- 实物包结论：`PASS`
- 本报告只判断 B 通过私有渠道交付的这一个 ZIP；通用构建器的两个 P1 另见 INT-M2 定向复验报告。

## ZIP 与成员安全

- 共 17 个普通文件，ZIP CRC 通过。
- 无危险或非规范路径、重复成员、符号链接、额外成员或缺失成员。
- 成员严格为 1 份 Manifest、1 份 snapshot、1 份 README 和 14 个 Artifact。
- 包内不存在 `.task`、`.tflite`、`.pt`、`.pth`、`.ckpt`、`.onnx`、`.safetensors`、`.gguf`、`.pb` 或可疑模型文件名。
- 12 份 JSON 全部可解析；3 张 PNG 均为单帧且可完整解码；timeline SVG 可解析，不含脚本、href 或 URL 引用。

## 哈希与引用闭合

- snapshot SHA-256 与 Manifest 一致：`31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`。
- Manifest 14 行 Artifact 的大小与 SHA-256 逐项复算通过。
- Evidence 中 14 条 Artifact 引用与 Manifest 完全一致；路径无重复，哈希均为小写 64 位十六进制。
- Case 的 before/after 原图字节 SHA-256 均与 `case_smoke_001` 冻结字段一致。

## 真实快照合同

- 项目正式 Pydantic Schema、Case/Run/Evidence/Report 身份及引用校验全部通过。
- 同一 `case_smoke_001`、同一 `run_2d366bd28a0a46658edb27521f28fc8c` 下为 8 模块、8 Evidence、14 Artifact。
- 8 个模块全部 `completed`；`fallback_count=0`，`precomputed_count=0`。
- Report 为 `verdict=insufficient`、`evidence_sufficiency=low`、`input_quality=degraded`；高风险排序分仍保留未校准和证据不足边界。
- 项目正式快照审计七项全部通过：合同/引用/Artifact、8 模块完成、指标防夸大、无业务 fallback、无 fixture Evidence、隐私扫描 0 项、真实运行档通过。

## 数据处置

- 原始 ZIP 保留在 A 机 D 盘私有下载目录，不进入 Git/Git LFS。
- 临时解压目录和临时视觉副本已删除。
- 本包没有模型权重，不改变 IML-ViT 权重不可再分发边界。

实物包通过不等于构建器通过。当前 INT-M2 总体仍因构建器可误装模型文件且硬编码 `contains_model_weights=false`、以及验证后复制前的哈希竞态保持 `CHANGES_REQUESTED`。
