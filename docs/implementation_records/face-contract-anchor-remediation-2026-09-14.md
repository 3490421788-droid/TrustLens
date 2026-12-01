# 私有人脸合同两个P1及UTF-8/LF整改

收到A `2084c1795612baea5f241cada45a3bbbb78cdd54` CHANGES_REQUESTED。隐私和split批准不变；本端整改完成待A定向复验，不自动标PASS。

独立锚点 `configs/data/face_dataset_anchor_v1.json` 只从此前A正向逐字节核验的文字ZIP提取：整包SHA `e8b1f46721e142f0fbb4d6dc19285c0dafd9de9b0af0f9cd8a4081998a3bd294` 已核验。包含40源Case精确SHA、40确定性canonical SHA及96图片ID/SHA。Git冻结索引且loader固定语义SHA指纹，不从待验目录生成/读取索引，不提供调用者传入替代锚点参数；测试仅mock可信索引以构造合成负例。

准备器保留40份原始source_cases字节。验证器先比独立源SHA，再从源JSON确定性标准化，比较当前Case完整UTF-8/LF字节、canonical SHA、metadata处理史、图片ID/SHA及实际图片字节。重算全部包内receipt不能使变更Case/源/图片通过。

完整Manifest通过manifest_for从锚定源Case和独立冻结plan重建，并逐字段比较；许可、来源、source_type、content_type、generator_or_editor、data_version及完整active图SHA集合均不能变更。调用者plan也必须与仓库A裁决重建值一致。

UTF-8/LF同时收口：canonical Case、manifest、governance、receipt生成与验证拒绝BOM、CRLF、孤立CR及非法UTF-8；原始source_cases故意保留A冻结字节，不套LF改写。stage仍prepared_not_formally_admitted，全部indeterminate/weak、train冻结、禁止正式指标。正式Manifest新增0，不训练、不创建PR、不合并main。

当前完整私有目录 `/path/to/workspace/private_intake/face_restricted_dataset_prepared_2026-09-14_v3` 独立实际校验40Case/96图/31组通过，标准错误/警告0。v1/v2历史目录保留，不再按新门禁作为当前通过目录。

负向新增13场景+原私有准备6项，共19 passed；最终全仓844 passed/1 xfailed/1 warning，Ruff check/format、材料总账/原始库存回执、Git LFS通过。唯一warning为既有GBK help输出读取，xfail为延期P2。A原始四项错误接受探针已读取，新增回归改为拒绝断言，不把旧错误接受断言混入正式测试。

定向复验文字ZIP `a_face_dataset_contract_2026-09-14_v2.zip` 已上传回读120,007 bytes，SHA `56f40b00a28d066cc78616c3dfa5a80d3b1187ad63b62123d35d84e460b03fa4`，Drive ID `1UxJlE1Ee1icoFQtg3ixRo7aWml_j39iM`。124受管文件+外层回执，无图片；prepared_text含40源JSON，另有源JSON对照层。A复用先前批准图片按SHA重建，再跑 `python -m scripts.validate_private_face_dataset <prepared_text>`；只复验两个P1和编码合同，无需重审隐私/split。共享权限未改。
