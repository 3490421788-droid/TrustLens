# A 定向复验 B-VISION-01 / B-REVIEW-01（2026-09-13）

- 精确复验基线：`integration/INT-M2-UNIFIED@7d36c7eb463ae5d27e45e484c5961d9db3752b4a`
- B 整改提交：`247b1cb8023b52f5e43b79e61ad3ae4e9efd248b`
- 复验包：`a_retest_queue_2026-09-13.zip`
- ZIP：`12901 bytes`，SHA-256 `e9401ee53815079df1977f8d7e5bb9b1b1dda5815feae2da7bc01750a4baff3e`
- B-VISION-01：`CHANGES_REQUESTED`
- B-REVIEW-01：`CHANGES_REQUESTED`

## 包与基线

- 9/9 ZIP 成员 CRC32 可完整解压，无路径穿越、绝对路径或重复成员。
- Manifest 登记的 8 个非自身成员大小和 SHA-256 全部一致。
- `247b1cb` 位于 `7d36c7e` 的祖先链；结论不使用后续集成提交偷换指定基线。

## B-VISION-01 阻塞项

### P1：CLI 与 Adapter 重复占有同一 Artifact 目录

`scripts/run_iml_vit_adapter.py` 先对 Evidence、runtime 和 Artifact 目录取得外层联合 claim，随后 `IMLViTAdapter.analyze()` 又对同一 Artifact 目录取得内层 claim。无模型权重合同探针在模型执行前稳定返回 `ARTIFACT_CLAIM_CONFLICT`，正式 CLI 联合事务无法启动。

验收要求：只保留一层 Artifact 排他所有权，或把同一 token 显式传入 Adapter；覆盖模型调用前无自冲突、三目标同一提交点、失败回滚和修正后重试。

### P1：所有权丢失后旧事务仍触碰新 owner

在 post-publish 窗口替换 claim token 和正式目录后，Adapter 返回 `ARTIFACT_CLAIM_LOST`，但新 owner 的 `new-owner.txt` 已被旧事务删除。错误码正确不等于回滚边界正确。

## B-REVIEW-01 阻塞项

### P1：所有权切换后仍删除新 owner 目录

同一晚期所有权切换探针返回 `ARTIFACT_CLAIM_LOST`，但新 owner 文件已丢失。共享 Artifact 事务必须在每次移动、删除或恢复前校验精确 token，不能用旧的 check-then-act 结果执行后续破坏性操作。

## 已通过范围

- IML PNG 像素、raw JSON 和 Evidence 统计的量化容差闭合。
- IML 未校准分数和 `insufficient` 语义保持。
- 评论取证既有覆盖、单事务回滚和修正后重试测试通过。
- 整改专项：`31 passed`；精确基线 Python 全仓：`607 passed, 1 xfailed`。
- `ruff check .` 通过；整改涉及的 6 个文件 format check 通过。

## 边界

- A 机未持有冻结 IML-ViT 源码与 checkpoint，本轮未重跑真实 IML 推理；新 P1 均是不依赖权重的事务合同问题。
- B-REVIEW-01 的正式评论开发集、阈值校准和正常促销误报率仍未完成，即使 P1 修复也不能直接标记 `DONE`。
- 本轮未修改 B 或 integration 分支，未创建 PR，未合并 `main`。
