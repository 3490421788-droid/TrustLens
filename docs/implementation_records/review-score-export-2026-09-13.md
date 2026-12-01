# 本端独立任务：评论分数产物导出链路（2026-09-13）

基于 `35ef7232e232b4cb454e752bd1bb7bd169e7d50f` 的离线阈值诊断器，补齐分数来源与缺分数回执。未修改待 A 复验的 Adapter、生产 API、正式配置或冻结 ZIP。

## 输入与运行

`scripts/export_review_scores.py` 接受一个或多个私有 UTF-8 JSON bundle。每个 bundle 是严格对象，包含 `assignment`、`case`、`run`、`evidence` 四项；后三项使用现有 Case/Run/Evidence 合同，assignment 使用 ReviewScoreObservation，但 score 必须是 null。

assignment 只提供候选标签、cohort、来源组/切分和事先冻结的模型/score/数据版本。不要简单从任意待测产物抄版本来规避门禁；也不能把该侧表当成获批 Manifest 或 EvaluationGroundTruth。

```powershell
python scripts/export_review_scores.py --bundle path/to/bundle.json `
  --artifact-root path/to/run-root --output path/to/scores.jsonl `
  --receipt path/to/receipt.json
python scripts/diagnose_review_thresholds.py --scores path/to/scores.jsonl `
  --output path/to/diagnostics.json
```

以上路径为占位符，须指向实际私有 bundle 与 Artifact 根目录。可重复 `--bundle`；默认不覆盖已有文件，显式 `--overwrite` 也不能覆盖 bundle/Artifact 输入。分数 JSONL 与 receipt 使用联合发布 claim，不能混用新分数和旧回执。

真实 bundle 含原始评论，应保存在 `/path/to/workspace/private_intake/` 等私有目录，不进入 Git/Git LFS。如需跨机传输，按项目规则上传 Google Drive“比赛数据”，不得直接公开。此轮未生成、复制或上传任何真实评论 bundle。

## 分数取用门禁

1. Run 必须终态，Case ID 与 assignment/Run/Evidence 一致；每份 Evidence 必须且只能属于一个模块输出。只取 review_forensics 模块的唯一评论 Evidence，不误取融合 Report 风险。
2. 只支持现有 BGE-M3/HDBSCAN producer 和固定 v3 预处理；实际模型 revision 与 threshold_version 必须匹配 assignment 预先冻结版本。
3. 在现有 ID 引用校验外，重新计算每条评论规范化 JSON 的 SHA 和全评论集合 SHA，与全部 source_refs/input_sha256 对齐，防止同 ID 不同原文混入评测。
4. 所有声明 Artifact 文件哈希通过；单独读取受 64 MiB 上限约束的 raw JSON 字节快照，并从同一份字节验证哈希和解析。发布文件在初次验证后被替换仍会失败关闭。
5. raw 风险/原始分数、输入质量、证据强度及评论数必须与 Evidence/Case 一致；簇和噪声 ID 必须无重复完整覆盖 Case 评论，信号 ID 不得引用不存在的评论。
6. fixture 运行、失败/fallback 模块、预计算、非 acceptable 输入、low 证据强度或 insufficient/unavailable/unknown relation 都导出 score=null，并写明原因。合规完成模块的 risk_score 才可导出；缺失模块/输出同样保留缺分数，而不是删样本或填 0。

合同/哈希/版本损坏直接拒绝整个导出，错误输入不修改旧输出。此类损坏不是“正常负例”。缺失输出的版本无法核验，回执明确 `version_verified=false`；导出文件随后还经过样本重复、模型/score/数据版本一致及 validation/test 来源组隔离检查。

## 回执与验证

回执含 sample/run/evidence ID、原始 JSON 哈希、bundle 字节哈希、最终分数 JSONL 哈希、版本核验状态、缺分数原因。不会复制评论原文、其他 Artifact 内容、绝对路径或模型文件；ID 与哈希回执仍按私有运行产物处理。

- 22 项专项通过：实际 Adapter 合同产物导出、fallback/precomputed/fixture/insufficient/degraded 缺分数、原文/输入哈希/source_refs/raw/簇分区/预处理/版本/手填分数/来源域/终态/所有者门禁，以及导出 CLI 到诊断 CLI 的连跑和旧文件保护。
- 原始产物晚期替换探针通过；两源文件 mypy 与全仓 Ruff 通过。
- 测试 backend 为确定性合同替身，不是模型推理效果。没有新增正式样本、数据准入或校准阈值。
- 最终全仓实际回归：671 passed、1 xfailed（既定延期 P2）；CLI --help、格式与 diff 检查通过。

本轮保持正式指标 blocked、运行阈值未改变；正式评论开发集、授权/独立标签审阅、阈值冻结和真实促销误报率仍未完成。A 既有事务复验状态不变；不推进服务器或延期 P2。

## 补充负向验收

后续继续新增 7 项场景，专项累计 29 passed：分数已发布后回执 replace 失败，两目标恢复旧版本，marker/临时文件/备份清理后修正重试成功；receipt 指向 bundle/raw 输入及两输出同名均被拒绝；failed/timed_out/skipped 且无 Evidence 时，缺分数回执同时保留模块状态、Run 失败、fixture、fallback 与预计算原因。未修改获 A PASS 的 Adapter 或共用发布实现，只补评测导出层的原因完整性。

新增源文件变更 mypy 通过，全仓 Ruff/diff 检查通过；最新全仓结果在执行看板登记。以上为确定性合同测试，不是正式数据或模型效果验收。
