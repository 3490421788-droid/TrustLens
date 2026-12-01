# A 人脸受限准入与发布元数据验证日志（2026-09-14）

审核角色：`member_a_independent`

审核时间：`2026-09-14T14:41:53+08:00`

## 冻结基线

- `origin/integration/INT-M2-UNIFIED`：`2f9d8a9b8ef8afd3de053503b4b2df1c97cfe768`。
- 审核在独立工作树和独立 A 分支执行，未合并 B 分支或 `main`。
- 来源裁决：`ec3d38ad3d8fc254ec8b99fd94ee622783c48135`、`6f652673c175e2ec32bbdcb92f2c7b1041c603d8`。

## 治理与发布包

- 治理 ZIP：2,863 bytes，SHA-256 `596b567129ad854b432c83d38cc8b4d6caf79e8bddc41d842b3b7e11e1e8fe0e`。
- 发布 ZIP 三片哈希、重组后 34,045,755 bytes、SHA-256 `3721f6fd9ee539d80f432f8410fce49390322e9f9aea4d029e052f9ddf78f9b3` 均匹配。
- 重组 ZIP 11 个成员，CRC、路径安全、重复/加密/符号链接检查通过；10 个受控载荷及外层回执闭合。
- 发布包独立审计：3 Case、6 张 RGB PNG，`metadata_review_count=0`、`release_blocker_count=0`、`formal_new_cases=0`。
- 40 Case / 31 人物组计划与 A 历史裁决重建结果逐字段一致；35 个既有 train 不变，5 个 proposed train 精确为 009/013/017/020/026，无人物组跨 split。

## 冻结输入补包

- 文件：`a_face_frozen_inputs_2026-09-14_v1.zip`。
- 大小：9,904,938 bytes。
- SHA-256：`67a4486a1d8c2ab45747fc2dc4d36693490478983a9f6ca7349395499d8ba81c`。
- 8 个成员（外层回执 1 + 受管载荷 7）；CRC、精确成员集合、大小、SHA-256、路径安全、重复成员和加密检查通过。
- 6 张原始 JPG 的实际字节 SHA-256 与输入清单、外层回执及既有冻结输入引用 6/6 一致。
- 6 张对应 PNG 的实际字节 SHA-256 与输入清单、发布回执及 Case 引用 6/6 一致。
- 对每张原图执行 `ImageOps.exif_transpose(original).convert("RGB")`，与对应 PNG 比较 mode、size 和 `tobytes()`；6/6 逐字节一致，错误数 0。

逐图结果及完整哈希见 [metadata-verification.csv](metadata-verification.csv)。

## 仓库门禁

- 补包生成工具专项：`3 passed`。
- `ruff check`：通过。
- `ruff format --check`：通过。
- Git 与 Git LFS 跟踪列表中未发现六张私有输入原图。
- 基线全仓结果沿用本次独立审查此前已完成的 `813 passed, 1 xfailed`；本轮新增提交仅增加补包工具、3 项专项测试、交接和看板记录。

## 最终裁决

- 前次唯一阻塞项“缺少六张输入原图，无法独立复算”已关闭。
- 总体 `PASS_WITH_NOTES`；未通过清单为 0。
- 五个 proposed split 批准为 `train` 且冻结；全部 Case 仍为 `indeterminate/weak`，不可进入正式效果指标。
- 正式 Manifest 增量仍为 0，需另开受控准入提交；本轮不创建 PR、不合并 `main`。
