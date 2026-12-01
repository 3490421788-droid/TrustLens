# B 对 Evidence 1.1 的迁移结果与 A 复核请求（2026-08-06）

> 更新：A 首轮审阅 `0b11509` 的全部 `CHANGES_REQUESTED` 已由 B 在 `ff3dc50` 修复。最新复验入口见 `docs/handoffs/a-retest-b-evidence-1-1-2026-08-06.md`；本文件后文保留首次请求的历史上下文。

## 结论

B 已在专属分支 `b/B-FACE-01` 合入 A 的 `a/A-SCHEMA-01` 最新合同，并完成 MediaPipe 正式 Adapter 的 Evidence 1.1 严格迁移。没有保留旧 Evidence 1.0 兼容路径，没有修改 `main`，也没有创建 Pull Request。

IML-ViT、CO-SPY、AIDE 当前仓库中只有隔离环境下的真实模型稳定性运行器，尚不存在会输出旧 Evidence 的正式 Adapter，因此没有历史正式 JSON 需要迁移。A 的新合同可以表达三者的规划输出：IML-ViT 使用 mask/heatmap Artifact 和强类型预处理链，CO-SPY/AIDE 使用确定性 raw_output Artifact。B 不需要私自扩展 Schema 字段。

## MediaPipe 已完成项

- Evidence 固定为 `schema_version="1.1"`；
- before/after 两个 `source_refs` 及主要 after `input_sha256` 均与 CaseImage 哈希闭合；
- 每份成功 Evidence 输出 `alignment` PNG 和 `raw_output` JSON 两个 Artifact；
- Artifact 从内存 payload 计算期望哈希，成组暂存后逐文件重算一致才整体发布，并在返回前再次复核；
- `mask_artifact_id=null`，不再把对齐图冒充 mask；
- 变换链只描述 before/source，包含实际 `color_convert` 和完整 `align`；输入边界拒绝非 RGB 和需要 EXIF orientation 纠正的图片；
- 输入文件修改时仍在模型执行前以 `INPUT_HASH_MISMATCH` 拒绝；
- 产物缺失、不可读、临时落盘损坏或发布后修改时统一以 `DATA_INTEGRITY` 拒绝；
- 首轮整改后专项门禁 `93 passed`、全仓 `217 passed`。

## 真实模型复验

锁定模型：MediaPipe Face Landmarker Task，SHA-256 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`。

12 个 smoke Case 的结果：

| 项目 | 结果 |
|---|---:|
| 合法 Evidence 1.1 | 7 |
| 结构化 Adapter 失败 | 5 |
| `FACE_COUNT_UNSUPPORTED` | 5 |
| 未捕获异常 | 0 |
| `INPUT_HASH_MISMATCH` | 0 |
| 复核 Artifact | 14 |
| Artifact 哈希不一致 | 0 |

本地忽略报告 `artifacts/mediapipe_case_matrix_evidence_1_1_2026-08-06.json` 的 SHA-256 为 `79cf55223658573b1b25850d7f4b036ef9fedda304c1ccb2049dc5c470548206`。

## 请 A 配合的下一步

1. 拉取 `b/B-FACE-01`，独立审阅多 Artifact 目录事务、落盘后哈希复核和 MediaPipe `transform_chain` 是否符合 Evidence 1.1 设计；
2. 在后续专门的集成分支执行 A/B 联合验证，不直接把任一任务分支合入 `main`；
3. 继续独立复核 B-DATA-00 的弱标注和提交包；
4. 在第二台电脑完成 Git LFS 非指针、Case 校验和跨机 SHA-256 对照。

服务器标准档仍受 `B-SERVER-01` 的账号、共享盘和真实 GPU 配置阻塞，这不属于 Schema 缺口。IML-ViT、CO-SPY、AIDE 的正式 Adapter 应作为 B-VISION-01/B-AIGC 后续实现，不把“可由合同表达”误写成“已经完成正式接入”。
