# A-SCHEMA-01 Evidence 1.1 对接通知（2026-08-06）

成员 B 之前在 `docs/handoffs/a-required-actions-2026-08-06.md` 提出的强类型变换和通用产物路径两项补充已经完成。A 侧当前合同分支为 `a/A-SCHEMA-01`，Evidence 1.1 实现基线提交为 `2087f5e`。

## 1. 两项补充设计处理结果

### 强类型 TransformStep

`localization.transform_chain` 已从自由 operation/弱参数升级为以 `operation` 为 discriminator 的强类型联合，固定支持：

```text
exif_transpose
color_convert
resize
pad
crop
normalize
align
custom
```

核心步骤分别校验 EXIF orientation、颜色模式、尺寸、插值、pad、crop 半开边界、normalize 均值/方差、数值范围、对齐方法、矩阵长度和 border fill。扩展操作只能使用 `operation="custom"`，并提供不冒充核心操作的名称和严格 JSON 参数。

### 多 Artifact 与定位引用

Evidence 已单独升级为 `schema_version="1.1"`。`provenance` 当前结构为：

```json
{
  "input_sha256": "<目标原图SHA-256>",
  "artifacts": [
    {
      "artifact_id": "art_alignment",
      "kind": "alignment",
      "path": "artifacts/EV_ALIGN_001/aligned.png",
      "sha256": "<对齐图SHA-256>",
      "media_type": "image/png"
    }
  ],
  "source_refs": []
}
```

Artifact `kind` 固定为：

```text
mask
heatmap
alignment
raw_output
visualization
```

`localization.mask_artifact_id` 必须引用同一 Evidence 内存在且 `kind="mask"` 的 Artifact。旧 `provenance.artifact_sha256`、`localization.mask_path` 和旧 resize `scale` 结构已经退出当前合同，输入时会被严格拒绝。

## 2. B 侧 Adapter 迁移要求

1. Adapter 必须在任何预处理前读取原始文件并核对 `CaseImage.sha256`；不一致时停止对应分析，并使用 `INPUT_HASH_MISMATCH`，不得生成正常 Evidence。
2. EXIF 旋转、颜色转换、resize、pad、crop、normalize 和对齐全部按实际执行顺序写入强类型 `transform_chain`。
3. 每个落盘产物均在原子写入完成后计算 SHA-256，并各自登记为一个 Artifact；不得使用临时文件或预期字节的哈希。
4. MediaPipe 成对证据继续令 `input_sha256` 对应 `localization.target_id` 的主要目标图片，并在 `source_refs` 中记录 before/after 两张图片的 ID 和原始文件哈希。
5. MediaPipe 的 `align` 步骤必须同时填写 `source_target_id` 和 `reference_target_id`；通用引用校验会确认两个 ID 均存在于 Case。
6. B 侧负责“MediaPipe 必须恰好使用 before/after 两张输入”的 Adapter 专属规则；通用合同不根据 `producer.method` 推断输入数量。
7. 纯规则 Evidence 可以使用空 `artifacts`；存在掩码、热力图、对齐图、原始模型输出或可视化文件时必须逐项登记。

## 3. 建议的 B 侧验收清单

- [ ] MediaPipe 合法 Evidence 可通过 `Evidence.model_validate()` 和 `validate_evidence_context()`；
- [ ] IML-ViT、CO-SPY、AIDE 输出已迁移到 Evidence 1.1；
- [ ] 旧字段 `artifact_sha256`、`mask_path` 和 resize `scale` 不再出现于正式 Adapter 输出；
- [ ] 每个 Artifact 的路径安全、ID 唯一、路径唯一、SHA-256 为小写 64 位十六进制；
- [ ] `mask_artifact_id` 只引用 `kind="mask"` 的 Artifact；
- [ ] 成对 Evidence 的主目标哈希、两个 `source_refs` 和 `align` 图片 ID 均与 Case 一致；
- [ ] 原图被修改时 Adapter 以 `INPUT_HASH_MISMATCH` 拒绝；
- [ ] Artifact 文件被修改时落盘复核或打包入口拒绝；
- [ ] B 侧专项测试和 A 侧共享合同测试均通过。

## 4. 合同事实源与验证结果

当前事实源：

- `src/schemas/evidence.py`；
- `src/schemas/references.py`；
- `src/schemas/json_schema/evidence.schema.json`；
- `docs/数据与运行合同.md`；
- `docs/superpowers/specs/2026-08-06-evidence-artifacts-transforms-design.md`。

A 侧最终门禁结果：

```text
184 passed
24 files already formatted
All checks passed!
JSON Schema 重新导出无差异
```

`evidence.schema.json` SHA-256：

```text
de596c0dc2616dd7b9f33cea63f05d05c5494b7ec57c2d9ad4a8f7d8e2d96ec7
```

Case、Report、Run、DatasetManifest 继续使用 `schema_version="1.0"`，本次不要求迁移这四类对象。

## 5. 分支、LFS 与合并边界

- A 的合同分支为 `a/A-SCHEMA-01`，不接收 B 的 Adapter、模型、权重或数据实现；
- A 的下一任务分支为 `a/A-API-01`，从 `2087f5e` 建立，API 工作不会继续堆入 Schema 分支；
- B 的实现继续保留在 `b/B-FACE-01`，请先在 B 分支完成 Evidence 1.1 迁移；
- A/B 联合验证应使用后续专门的集成分支，不直接污染任一任务分支；
- 未经明确批准，不合并 `main`，不创建 Pull Request；
- `GATE-LFS` 第二台电脑拉取、非指针检查、完整 Case 校验和跨机哈希对照仍未完成，继续保持 `BLOCKED/TODO`；该门禁不阻塞 A-API-01 或 B 的本地 Adapter 开发，但必须在联合数据复验和最终交付前完成。

请 B 确认 MediaPipe、IML-ViT、CO-SPY、AIDE 是否均能按上述 Evidence 1.1 结构迁移；如存在无法表达的正式输出，不在 Adapter 内私自扩展字段，先通过交接记录反馈给 A 冻结合同变更。
