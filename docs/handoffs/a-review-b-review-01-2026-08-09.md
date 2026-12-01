# B → A：B-REVIEW-01 评论异常本地合同层独立审查请求

请基于 B 后续提供的 `b/B-REVIEW-01` 精确提交进行独立审查。当前只审本地合同层，不把 fixture 或本机 smoke 当成真实效果验收，不要求合并 `main`。

## 请重点检查

1. Case 原始评论是否保持不变，规范化是否只用于模型分析；
2. 簇 ID 是否跨 HDBSCAN 原始标签稳定，所有簇是否能回查真实 Comment ID；
3. 时间统一 UTC+8、60 分钟窗口和 SVG 时间图统计是否一致；
4. 缺时间/账号字段是否不会变成风险证据，行为字段不完整时 `risk_score` 是否确实不超过 `0.30`；
5. `calibrated_score=null` 和限制说明是否足以避免把排序分称为造假概率；
6. Comment `source_refs.sha256` 使用“单条 Comment 规范化 Pydantic JSON”语义、`input_sha256` 使用按 Comment ID 排序的集合聚合哈希是否可以冻结；
7. Evidence/跨对象校验前是否不会发布 Artifact，发布后哈希失败是否由目录事务回滚；
8. 模型/依赖/空输入失败是否使用稳定错误码且零落盘；
9. 1000 条测试是否只被陈述为合同压力，未冒充真实 BGE 性能；
10. 真实 smoke 中出现的小样本过聚类是否已正确保留为后续开发集校准阻塞，而非被写成检测通过。

## 当前边界

- 状态：`DOING`；
- 已完成：本地核心分析、Evidence 1.1、JSON/SVG Artifact、专项测试和真实 BGE/HDBSCAN smoke；
- 未完成：正式评论开发集、阈值校准、正常促销误报率、真实 1000 条性能和服务器 standard；
- A 独立审阅前不更新为 `REVIEW`；上述验收完成前不更新为 `DONE`。

本轮不创建 PR、不合并 `main`。
