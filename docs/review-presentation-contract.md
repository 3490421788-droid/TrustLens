# B 评论展示字段 v1

评论 Evidence 的 localization.comment_ids 因现行 Schema 约束不能留空，可能表示整次审阅范围。页面高亮应读取 localization.transform_chain 中 name=review_signal_presentation 的 custom 步骤参数，避免把审阅引用直接渲染成异常高亮。此为 B 方法专用结构，未修改 A 通用 Schema。

参数示例（无候选）：

```json
{
  "version": "review_presentation_v1",
  "localization_policy": "review_localization_v3_observable_repetition",
  "scope": "review_scope_only",
  "reviewed_comment_ids": ["c1", "c2"],
  "highlight_comment_ids": [],
  "reasons": [],
  "conclusion": "insufficient_evidence",
  "score_is_probability": false,
  "coordination_assessed": false
}
```

有候选时 scope=candidate_signals，reasons 为 code=normalized_text_repetition 与对应 comment_ids 的列表。候选只能表示观察到重复，不可渲染为已确认水军或虚假。主题组仍在 raw_output.json 中。

build_review_presentation 根据原 Comment 文本再次计算重复，验证高亮集合与解释集合相符；仅接受 v3 定位策略。它在 Evidence 校验与 Artifact 发布之前执行，失败不会发布本次产物。

消费者须验证版本、范围及引用；遇到旧 Evidence 无此步骤时，不应猜测高亮语义，可展示原始 finding 与审阅引用并注明旧版本。页面消费与联合演示仍由 A/B 后续验证，本分支没有前端源文件。
