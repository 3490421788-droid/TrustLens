# 评论定位 v2（待独立复核）

## v3 后续修正（优先于下方历史记录）

定位现在统一依据规范化重复文字，字段齐全也不再触发整簇定位。语义簇、时间分布、评分统计仍保留；近义改写及账号协同尚未实现判定，限制明确提示可能漏检。无定位候选时 Evidence relation=insufficient，避免单凭较高的未校准排序分输出 supports。规则版本标记 review_localization_v3_observable_repetition，Adapter preprocess_version 更新为 localization_v3。

这修正的是“字段存在即异常”的不当推断，不构成完整协同检测器。风险排序公式仍未校准，界面需配合 review_scope_only 标记。后续仍需验证改写型异常与正常营销活动。

缺少完整时间/账号字段时，语义聚类仅保留主题关系，suspicious_comment_ids 只返回规范化后重复文字；重复被 HDBSCAN 归为 noise 时也保留该信号。新增 duplicate_comment_ids 方便审阅原因。原有风险排序公式保持不变，完整行为字段下原候选定位仍待后续校准，不能将字段齐全视为协同证据。

Evidence 合同要求 comment_ids 非空，无候选时仍引用审阅范围，但 finding 明确“未定位到待核查评论”，limitations 标记 localization_scope=review_scope_only。消费者需根据此标记避免异常高亮整个审阅范围。该标记目前没有新增为通用 Schema 字段；联合界面验证仍待完成。

本次改变定位策略，预处理版本记录为 review_nfkc_whitespace_punctuation_localization_v2。聚类、模型 revision 和风险分阈值保持原值。缺行为的近义异常也可能不再定位，必须与正常场景一同报告召回损失，不宣称全面解决误报。

专项覆盖：无行为近义评论保留主题但不定位、重复噪声保留信号、Adapter 无候选审阅范围文案和 Evidence 上下文通过。现有 Artifact 事务测试继续执行。
