# A 独立审查 B-REVIEW-01 评论取证本地合同

- 被审基线：`b/B-REVIEW-01@37c679c528922d4b336d1f41ff8cc07f6a6f6b5b`
- 结论：`CHANGES_REQUESTED`
- P1：1
- P2：0
- 状态边界：即使本 P1 修复，本任务仍不能直接标记 `DONE`。

## 已通过

- Case 原始评论不改写；NFKC、空白和重复标点规范化只用于分析副本，表情保留。
- Comment `source_refs` 使用逐条规范化 Pydantic JSON SHA-256；集合 `input_sha256` 按 Comment ID 排序聚合，语义可以冻结。
- HDBSCAN 原始标签不外泄，簇按成员 Comment ID 确定性编号；簇、噪声和展示理由均可回查真实 Comment ID。
- 时间统一 UTC+8；60 分钟滑窗与小时 SVG 使用同一时区。
- 缺时间/账号不会作为字段缺失风险，行为字段不完整时 `risk_score<=0.30`；`calibrated_score=null`，限制明确不是造假概率。
- `review_scope_only` 与 `candidate_signals` 已区分，语义主题邻居不会自动成为异常高亮。
- 补齐仓库固定的 `hdbscan==0.8.44` 后，专项 `20 passed`，指定分支 Python 全仓 `353 passed`，Ruff check/format 通过。
- B-STRESS 私有报告补充了真实 BGE-M3 + HDBSCAN 的 1000 评论本机 20 次稳定性证据；它仍不是准确率或正常促销误报率。

## P1：Artifact 覆盖回滚没有事务所有权

共享 `write_artifact_set()` 以“目标目录是否存在”判断所有权，覆盖时直接把目录移为 backup；落盘后校验失败会无条件递归删除当前目标并恢复旧 backup，没有 claim/token/journal 验证。

A 探针在 post-publish 校验窗口把目标替换为新的 owner 目录并触发 `DATA_INTEGRITY`。旧事务随后删除了 `new-owner.txt` 并恢复自己的旧目录，证明并发覆盖或所有权切换时可越权删除新结果。该问题影响 JSON/SVG 成组发布与安全重试。

验收条件：

1. 普通与 overwrite 请求在模型加载前取得同一 Artifact 目录的排他 claim；
2. rollback/finalize 必须核对本事务 token，所有权丢失返回稳定错误且不得触碰新 owner；
3. 覆盖备份、post-publish 哈希失败、claim 释放失败和修正重试均有负向回归；
4. 正常结束无 claim、tmp、bak 或 journal 残留。

复现探针：`tests/unit/reviews/test_a_review_queue_probes.py`。

## 仍保留的任务边界

正式评论开发集、阈值校准、正常促销误报率和服务器 standard 仍未完成。B-STRESS 可以关闭本地 1000 评论工程性能缺口，但不能替代这些数据与效果验收项；因此 B-REVIEW-01 继续保持 `DOING`。
