# A 人脸受限准入与发布元数据复核（2026-09-14）

审核基线：`integration/INT-M2-UNIFIED@2f9d8a9b8ef8afd3de053503b4b2df1c97cfe768`

来源裁决：`a/A-FORMAL-DATA-REAUDIT-2026-09-13@ec3d38ad3d8fc254ec8b99fd94ee622783c48135`、`a/A-FACE-PRIVACY-CLOSURE-2026-09-14@6f652673c175e2ec32bbdcb92f2c7b1041c603d8`

审核角色：`member_a_independent`

审核完成时间：`2026-09-14T14:41:53+08:00`

## 结论

本轮结论为 **PASS_WITH_NOTES**。上一轮因缺少六张冻结输入原图而保留的 `CHANGES_REQUESTED` 已关闭：补包、输入哈希、输出哈希及 EXIF 转正后的 RGB 像素链均由 A 从实际字节独立复算通过。

- 治理包、发布分片、重组 ZIP、外层/内层回执及精确成员集合通过；发布包 3 Case、6 图，正式新增仍为 0。
- 冻结输入补包大小 `9,904,938` bytes，SHA-256 `67a4486a1d8c2ab45747fc2dc4d36693490478983a9f6ca7349395499d8ba81c`；8 个 ZIP 成员 CRC、路径安全、成员集合和 7 个受管载荷回执通过。
- 6/6 输入文件 SHA-256 与冻结 Case 引用及补包清单一致；6/6 PNG 输出 SHA-256 与发布回执及 Case 引用一致。
- 6/6 原图执行 `ImageOps.exif_transpose(...).convert("RGB")` 后，尺寸和 RGB 像素字节与发布 PNG 完全一致，未缩放。
- 012/016/018 的发布 PNG 均为 RGB，递归 EXIF、XMP、文本和 ICC 检查无阻塞；原尺寸视觉复核未见方向或明显颜色异常。
- 40 Case / 31 人物组治理计划与既有 A 裁决确定性重建一致，无人物组跨 split。

## Split 批准

明确批准 `case_candidate_real_009`、`013`、`017`、`020`、`026` 的 proposed split 为 `train`，并冻结 split。其余 35 个既有 `train` 决定保持不变。

该批准只完成受限数据拆分治理，不等于把数据写入正式 Manifest，也不产生正常/篡改真值。40 Case 均继续保持 `indeterminate/weak`；隐私裁剪或遮挡只作为处理史，不能用于正式效果指标。`013/img_02` 与 `020/img_02` 仍不得作为“正常/未篡改”真值。

## 非阻塞备注

- 用户已确认本轮审核所需用途许可；A 未取得平台或权利方附件的独立回读，因此记录为用户明确确认，不改写为平台书面许可。
- ICC 已从发布副本剥离；逐像素一致证明转正后的 RGB 数值未变化，不主张跨色彩管理软件的显示等价。
- 正式准入、数据/GT 门禁及 Manifest 修改必须另走受控提交，本报告不自动执行。

## 审核产物

- [六图哈希与像素验证](metadata-verification.csv)
- [五个 split 决定](split-decisions.csv)
- [验证日志](validation-log.md)
- [未通过清单](not-passed.csv)

## Git 边界

Git 仅记录无敏感审核摘要。私有 ZIP、六张原始 JPG、发布 PNG、绝对路径及临时审计脚本未进入 Git/Git LFS。本轮不创建 PR、不合并 `main`、不自动修改正式 Manifest。
