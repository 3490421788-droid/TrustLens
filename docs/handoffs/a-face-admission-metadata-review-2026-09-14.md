# A 人脸受限准入与发布元数据复核

## 最终裁决已收到：PASS_WITH_NOTES（覆盖下方历史待审状态）

A分支 `a/A-REVIEW-FACE-ADMISSION-METADATA-2026-09-14`，精确提交 `a197332d879672a1ed1c70b68fb669ec816c8d94`。补包及六张冻结输入/输出SHA、EXIF转正RGB像素链由A独立复算通过；唯一CHANGES_REQUESTED关闭。009/013/017/020/026五个train split已批准冻结，40 Case/31人物组方案一致。报告与逐项裁决见 `docs/reviews/a-face-admission-metadata-2026-09-14/`。

本审核收口完成；正式Manifest新增仍0，indeterminate/weak与禁止正式指标边界不变。正式准入另开受控提交及数据/GT门禁；不得将隐私派生作为正常/未篡改真值。下方为交接历史，不再要求补传或重新批准split。

## 冻结输入补包：已上传，待 A 独立复算

A 已反馈治理与发布包下载/机器审计通过：大小、整包SHA、CRC、目录、六张输出SHA与Case引用、40 Case/31人物组方案一致。唯一缺口为六张冻结输入，因此保持CHANGES_REQUESTED；本端不替A放行。

新增私有补包 `a_face_frozen_inputs_2026-09-14_v1.zip`，9,904,938 bytes，SHA-256 `67a4486a1d8c2ab45747fc2dc4d36693490478983a9f6ca7349395499d8ba81c`。已检查“比赛数据”无同名，再上传并按ID回读名称、大小及父目录。Drive ID `1VkR5WLGUd8fxP703T30s36vaCJnfg3Cz`，链接：（私有分享链接已移除） 。未改变共享权限。

包内 `payload/frozen_inputs/input_manifest.json` 含case_id/image_id/input_sha256/path及对应输出SHA；`payload/frozen_inputs/inputs/`为012/016/018各两张原始JPG，保持EXIF和字节不变，七个载荷文件及外层回执。仅供私有审核，禁止作为发布素材或进入Git/LFS。

本端逐图核验：来源Case引用SHA=此前receipt输入SHA=复制后SHA；EXIF转正后RGB与既有PNG输出逐字节一致，未重做输出/治理。本端结果不代替A独立复算。A应对六张输入重新SHA，并与前包输出验证 `ImageOps.exif_transpose(original).convert("RGB")` 的size/mode/像素字节一致，再回传裁决。本补包工具专项3 passed、Ruff通过；正式Manifest仍不变。

## 上传状态：分片交接文件齐全，待 A 内容复核

准入治理 ZIP 已上传成功并回读：2,863 bytes，SHA-256 `596b567129ad854b432c83d38cc8b4d6caf79e8bddc41d842b3b7e11e1e8fe0e`，Drive ID `1P1LeDcIAGh6wfxXYVCZbbDwKiyfhCtya`。

用户已手动补传 part001/part002，本端在“比赛数据”列表发现并按 ID 回读名称、大小和父目录：两片各16,777,216 bytes，与本地清单一致。part001 ID `1fKxMSEiL5QWzqjddqX9keABMn6XdavGU`，part002 ID `1CJGG3ZPlU1PoI2mUhPnw-FssTckqGJJg`。加上 part003（491,323 bytes）、分片清单（997 bytes）和重组脚本（740 bytes），分片交接文件已齐全。上传阻塞关闭；云端内容 SHA 与重组 CRC 仍待 A 下载后验证。本端没有重新下载大分片，不声称已验证云端内容哈希，不改变共享权限。完整 ZIP 为重组目标，并非另行确认上传的单文件。

分片目录：`/path/to/workspace/private_intake/a_face_metadata_release_2026-09-14_v1_parts/`。重组目标 ZIP 为 `a_face_metadata_release_2026-09-14_v1.zip`，34,045,755 bytes，SHA-256 `3721f6fd9ee539d80f432f8410fce49390322e9f9aea4d029e052f9ddf78f9b3`。分片001/002各16,777,216 bytes；SHA 分别为 `d3aa76aefa23c8d72de1db129937000b82dacde3d5580321119e1c951e03c27d`、`b68c6250dca8da296281d31909b9aff3e3bf09467ddaa2e070baa9505598f2c1`。part003 SHA `d5452481a49e2b3349742a1ca72493ef30fd31e3ca237ab2d2d28cb48123f942`。

下载后把带前缀的 `.parts_manifest.json` 改名为 `parts_manifest.json`，与三片及脚本放同目录再重组；不要混用首次本地未分片 ZIP 的不同容器哈希。

## 审核要求

1. 核验三片哈希、整包 SHA、CRC、十个受控载荷文件及外层回执。缺任一分片不能验收。
2. 012/016/018 六图：对照 receipt 输入 SHA 与 A 已审基包，输出 SHA 与 Case 引用一致；规范 EXIF 方向后的 RGB 像素逐字节相同，未缩放；递归 EXIF、XMP、文本、ICC 已剥离。ICC 去除不保证色彩管理显示等价，必要时做原尺寸视觉复核。
3. 独立确认治理计划40 Case/31人物组：35个已批准 train 保持不变，009/013/017/020/026 五个 proposed train 须明确批准或退回，不代填批准。
4. 全部 indeterminate/weak；隐私裁剪/遮挡不成为正常或篡改真值，不进入正式指标。人物组不可跨 split，来源与隐私处理史必须保留。
5. 回传 reviewer_role、含时区 reviewed_at、精确输入/输出 SHA、用途限制、split批准。正式落库另开受控提交及数据/GT门禁。本复核不创建 PR、不合并 main、不自动新增正式 Manifest。

来源裁决：`ec3d38ad3d8fc254ec8b99fd94ee622783c48135` 与 `6f652673c175e2ec32bbdcb92f2c7b1041c603d8`。本端工具专项17 passed；最终全仓813 passed/1 xfailed/1 warning，Ruff与LFS通过，不代表A独立通过。唯一warning为既有Windows GBK子进程help输出读取问题；xfail为延期P2。
