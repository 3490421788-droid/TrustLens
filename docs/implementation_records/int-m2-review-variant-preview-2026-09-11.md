# INT-M2 200 评论变体预览流水线

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 任务：提前闭合 `B-VAR-REVIEW` 的生成、父组继承与独立校验链。
- 结果：基于 12 个 synthetic smoke Case 生成 200 个评论集合变体，机器复验 200/200 通过。
- 状态：`B-VAR-REVIEW=DOING`；正式准入为 0，不能用于阈值校准或效果指标。

## 变体维度

17 种确定性配方覆盖：

- 单独或组合移除 timestamp、rating、account hash；
- 按 2、6、24 倍拉长同 Case 内时间间隔；
- 全体时间平移 7 天；
- 增加 1、3、8 条带唯一 ID/账号哈希的中性稀释评论；
- 复制第一条评论 1、3 次，但为新增记录分配唯一 ID 和账号哈希；
- 增加可被规范化器折叠的重复标点噪声。

每条变体都保存完整 Comment 合同、父 Case、父 group、父 split、源评论集合 SHA-256、输出集合 SHA-256、配方与参数。200 条按“配方优先、Case 次序”稳定生成：前 16 个配方各 12 条，标点噪声 8 条。

## 准入边界

- 父数据只有每 Case 两条团队自写合成评论，不能代表真实平台评论分布。
- 变体是评论集合扰动，不是 200 个独立 Case。
- 父 split 仅用于防止未来跨组泄漏；`formal_admission=false`、`label_inheritance=not_approved`。
- B-DATA-300、正式 GroundTruth 和独立审核完成前，不得计算评论真实性准确率、误报率或阈值。

## 真实产物复验

- 目录：`artifacts/review_variant_preview_200_2026-09-11/`（Git 忽略）
- 独立校验：`status=passed`、`record_count=200`、`error_count=0`。
- 父 DatasetManifest SHA-256：`7e5fd78f1f4a01a7c7de763448484aae619bc47025c36046e6e60c973e1422a8`
- 变体 Manifest SHA-256：`1ffbf7510d1fb690100ee5f3066df48f8cacf5044809924d52fe0c661e524ac5`
- Summary SHA-256：`79a29980d73e04445523d549201e5b0e1bddf56631eed738e2dd798aef5a6066`

校验器逐条重建 Pydantic Comment 合同，检查变体 ID 唯一、Comment ID 唯一、输出集合 SHA、评论数、正式准入标志以及 Summary 数量/操作统计。生成器拒绝覆盖已有目录，并在发布临时目录前运行同一校验。
