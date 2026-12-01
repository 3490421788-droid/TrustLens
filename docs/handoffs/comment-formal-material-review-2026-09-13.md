# 真实评论候选准入审核包：835条上传成功

第二批850行原始评论保持不改；现有候选派生层保留835条，排除15条（12条规范化完全重复、3条无评论内容占位）。候选层已移除原昵称、使用20位哈希化reviewer_ref、移除URL查询/片段，全部label为空，许可状态为platform_permission_unverified，仅限internal_competition_research_only。

## 上传与完整性

- ZIP：`comment_formal_review_2026-09-13_v1.zip`
- 本地：`/path/to/workspace/private_intake/comment_formal_review_2026-09-13_v1.zip`
- 大小：85,435bytes；15成员
- SHA-256：`9dc2386a882d7915f31f9e54542c6a6d164eb1dc0a72ae08ccccf0d96741acbd`
- Drive ID：`1hs4q7J_BukFj6Hbz-4DZ27svmiAKrW_j`

上传前同名搜索为空；上传success=true，上传后回读名称、MIME、大小和“比赛数据”父目录一致。未修改共享权限，不声明远端字节SHA复算。ZIP CRC、成员集合和逐文件载荷回读通过。

包内含835候选CSV、15排除回执、9份产品组REVIEW.md、产品组约束、质量审计、README和receipt；不含原始850行快照、原昵称、图片、模型分数或预填真假标签。私有伴随证据目录含已执行的 `reconciliation.ipynb` 和HTML预览，但二者在ZIP上传后生成，未倒称包内成员。

## 数据质量发现

| 项目 | 结果 |
|---|---:|
| 候选/排除 | 835 / 15 |
| 京东/天猫候选 | 269 / 566 |
| 产品组 | 9 |
| 脱敏reviewer_ref | 590 |
| 跨产品reviewer_ref | 31 |
| 缺review_time | 12 |
| 缺purchase_status | 96 |
| 正式标签 | 0 |

若产品同源及重复reviewer均不得跨split，9个产品连接为仅2个约束簇：京东3产品一簇、天猫6产品一簇。因此这批数据本身不能安全形成train/validation/test三路独立切分；至少需新增不与当前reviewer/产品来源相连的独立来源簇，或只把本包用于开发/审核而不作为三路正式评测集。

A须按9个产品组审核来源用途、正常促销对照的正向证据、协同行为所需账号/时间/文本证据、缺字段策略及额外近重复排除。不得以高分、相似措辞、密集时间或模型分数单独标真假；未获得证据的评论保持indeterminate/unlabeled。

第一批283条text-only评论不在本包：它没有商品和来源映射，保留为历史内部研究材料，不再要求逐条补造映射，也不作为正式准入候选。正式新增0，B-REVIEW保持DOING。

构建器 `scripts/prepare_comment_admission_review.py` 失败关闭候选/排除数量、schema、ID重叠、标签预填、昵称脱敏、URL跟踪参数、许可范围及来源哈希漂移。8项专项、Ruff、mypy通过。数据质量技能用于粒度、缺失、重复、谱系与泄漏审计；Notebook已从头执行并生成HTML，无原文输出。

未代表用户向A发送消息，未创建PR、未合并main，服务器与既定延期P2未动。
