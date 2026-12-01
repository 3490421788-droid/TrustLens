# A 人脸五 Case 隐私整改终验（2026-09-14）

审核基线：`integration/INT-M2-UNIFIED@853dee85067340e286eb37bc107047c8b488b44a`

A 前次复验：`a/A-FORMAL-DATA-REAUDIT-2026-09-13@ec3d38ad3d8fc254ec8b99fd94ee622783c48135`

审核角色：`member_a_independent`

审核完成时间：`2026-09-14T00:50:24+08:00`

## 结论

本轮五个 Case 的隐私整改结论为 **PASS_WITH_NOTES**：`case_candidate_real_009`、`013`、`017`、`020`、`026` 均为 `APPROVED_WITH_RESTRICTIONS`，前次指定的隐私问题已在本次审阅的干净发布 PNG 中关闭。

- 5/5 Case、10/10 发布 PNG 已做原尺寸视觉复核；未通过项为 0。
- ZIP 大小、SHA-256、CRC、路径安全、精确成员集合及外层/内层回执闭合。
- 10 张图的原始版、上次发布版、用户覆盖版、干净发布版共 40 个阶段哈希均从对应私有字节重新计算并匹配；10/10 干净发布哈希与 Case 引用一致。
- 10 张图均为 RGB PNG，未保留 EXIF、XMP、ICC 或文本块。

本结论只关闭这五个 Case 的本轮隐私复验项，不产生正常/篡改真值。五个 Case 继续保持 `indeterminate/weak`，split 为 `null`、`split_frozen=false`，正式 Manifest 不自动修改。任何训练、正式测试、公开发布或 Manifest 准入仍须遵守逐 Case 决定中的用途限制，并通过单独准入提交。

## 逐 Case 视觉依据

| Case | person_group | 视觉结论 | 决定 |
|---|---|---|---|
| `case_candidate_real_009` | `confirmed_person_001` | 两图未见可识别第三人、背景文字或资料内容；旧基包原尺寸隐私阻塞由本轮派生图关闭 | `APPROVED_WITH_RESTRICTIONS` |
| `case_candidate_real_013` | `confirmed_person_002` | `img_02` 的背景第三人已被实心遮挡，未见可识别人脸或文字残留；`img_01` 未见目标问题 | `APPROVED_WITH_RESTRICTIONS` |
| `case_candidate_real_017` | `confirmed_person_003` | 两图均为主体近景，先前相框人像、第三人或背景文字不再出现 | `APPROVED_WITH_RESTRICTIONS` |
| `case_candidate_real_020` | `confirmed_person_004` | 机构制服文字与资料区已出画或不可辨识；背景设备/屏幕内容在原尺寸下不可读 | `APPROVED_WITH_RESTRICTIONS` |
| `case_candidate_real_026` | `confirmed_person_008` | 两图未见可识别第三人；背景屏幕内容不可读 | `APPROVED_WITH_RESTRICTIONS` |

`013/img_02` 与 `020/img_02` 的实心遮挡边缘较明显，会形成可学习的编辑痕迹。该问题不阻塞隐私关闭，但这些图不得作为“正常/未篡改”真值或正式效果指标样本；使用时应保留隐私派生标记。

## 审核产物

- [逐 Case 决定](face-decisions.csv)
- [验证日志](validation-log.md)
- [未通过清单](not-passed.csv)

## Git 与准入边界

Git 仅记录本报告、决定和无敏感验证摘要。私有 ZIP、图片、原始路径及临时解压物未进入 Git/Git LFS。本轮不创建 PR、不合并 `main`、不修改正式 Manifest。
