# 需要成员 A 配合的事项（2026-08-06）

当前 B 侧所有可在本机独立完成的近期工作已经推进到以下协作边界。

## 1. A-SCHEMA-01 两项补充

### TransformStep 参数

当前只有：

```json
{"operation": "resize", "scale": 0.5}
```

IML-ViT 正式 Adapter 还必须准确记录 pad 尺寸与位置、crop box、normalize 均值/方差、目标尺寸和插值方式。请由 A 扩展为结构化参数；B 不会把参数拼接到 `operation` 字符串中绕过合同。

### 通用产物路径

`Provenance` 当前要求 `artifact_sha256`，但没有通用 `artifact_path`。MediaPipe 对齐图只能暂借 `localization.mask_path` 引用，CO-SPY/AIDE 的标量原始输出更没有合适路径。建议 A 增加安全相对路径字段并明确单产物/多产物语义。

## 2. B-DATA-00 独立标注复核

请查看：

- `data/cases/annotation_review_contact_sheet.jpg`；
- `data/annotation_review_queue.jsonl`；
- 每例的 `annotations/changed_region_weak_mask.meta.json`。

逐例确认主要变化区域是否存在明显漏标或过宽。当前标注只能保持 `weak_polygon_v1`，不得改称 Pixel-IoU 金标准。

## 3. GATE-LFS 第二台电脑验证

请在 A 的电脑：

1. 拉取 `b/B-FACE-01`；
2. 执行 `git lfs pull`；
3. 确认 36 个 `data/cases/**/*.png` 和联系表不是 LFS 指针文本；
4. 运行完整 Case 校验；
5. 核对 `data/dataset_manifest.jsonl` SHA-256 为 `7e5fd78f1f4a01a7c7de763448484aae619bc47025c36046e6e60c973e1422a8`；
6. 把机器、Git LFS 版本、校验结果和哈希发回 B。

## 4. 合并边界

- A 原分支 `a/A-SCHEMA-01` 未被改写；
- B 整合分支为 `b/B-FACE-01`；
- 在上述 Schema 与标注复核完成前，不把 B 分支合并到 `main`；
- B-SERVER-01 继续等待服务器账号、共享盘和真实 GPU 配置。
