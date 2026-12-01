# A 正式数据整改独立复验（2026-09-13）

审核基线：`integration/INT-M2-UNIFIED@d1ecbd7f15fd95cae6a20dad2764262563efc978`

A 前次裁决：`a/A-FORMAL-DATA-ADMISSION-2026-09-13@f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0`

审核角色：`member_a_independent`
审核完成时间：`2026-09-13T22:39:05+08:00`

## 总结论

本轮整体结论为 **CHANGES_REQUESTED**。五个复验 ZIP 的分片/整包哈希、路径安全、CRC 和回执均闭合；历史产品、合成、Image 2.5 与评论的原 P0/P1 整改已满足受限使用条件。人脸域仍有 5 个 Case 未关闭隐私问题，因此不能把整个数据整改里程碑标为 DONE。

| 域 | 审核规模 | 结论 | 受限通过 | 未通过 |
|---|---:|---|---:|---:|
| 历史产品 | 24 Case / 66 图 | PASS_WITH_NOTES | 24 | 0 |
| 人脸 | 40 Case | CHANGES_REQUESTED | 35 | 5 |
| 合成 | 22 Case / 29 图 / 7 mask | PASS_WITH_NOTES | 22 | 0 |
| Image 2.5 | 8 Case / 16 图 / 8 mask | PASS_WITH_NOTES | 8 | 0 |
| 评论 | 9 产品组 / 835 候选 | PASS_WITH_NOTES | 9 组 retain_unlabeled | 0 |

上述通过项均保持 `indeterminate/weak`，不产生正式正常/篡改、评论 organic/coordinated、产品真伪或功效真值，不进入正式效果指标。A 的裁决不会自动修改正式 Manifest；若要落库，必须另开提交并重新跑正式数据/GT 门禁。

## 权限与证据边界

用户在本轮再次明确确认：历史产品、合成、Image 2.5、评论以及人脸被摄者均具有所需用途许可。A 据此不再把“缺许可声明”作为阻塞项，但证据性质仍记录为**用户明确确认，未取得平台/权利方附件的独立核验**，不得改写成平台书面许可。

即使用户许可覆盖四类用途，A 仍按数据最小化设置更窄的技术用途：评论原文只允许内部无监督/定性分析及聚合或脱敏展示；人脸和产品发布只允许使用审阅通过的派生图；所有弱标签材料仅作开发或非指标演示。

## 仍未通过的 5 个人脸 Case

- `case_candidate_real_009`：旧基包原尺寸隐私问题未提供本轮覆盖图。
- `case_candidate_real_013`：既有背景第三方/文字隐私整改未提供本轮覆盖图。
- `case_candidate_real_017`：既有背景第三方/文字隐私整改未提供本轮覆盖图。
- `case_candidate_real_020`：本轮入选 `img_02` 仍可见机构制服文字和背景文件区域。
- `case_candidate_real_026`：本轮入选 `img_02` 背景仍出现可识别第三人。

退出条件：为上述每个 Case 提交新的去敏派生图、原件/人工版/发布版哈希链、更新 Case 与回执，并由 A 再做原尺寸视觉复核。不得只以“这些不影响”替代独立隐私放行。

## 非阻塞备注

- 人脸覆盖图中 5 张 PNG 保留 ICC 色彩配置，其中可见设备厂商描述，但无设备序列号、GPS 或拍摄时间。当前 `metadata_removed` 声明只列 EXIF/XMP/text，因此不判为合同失败；后续公开包建议统一剥离 ICC 或明确保留理由。
- `source_001`/`source_015` 的 4 个 HEIF 解码输出与旧 Case 图逐像素一致，输出字节和像素哈希均闭合；HEIF 原件未随旧五包或增量包提供，输入哈希只能与冻结 `original_inventory.json` 对照，不能由 A 重新读取原件字节。
- 评论包的 `domain_governance_DRAFT.json` 是统一四域治理结构，不能直接作为 `validate_comment_adjudication_return.py` 的 `comment_return_governance_v1` 输入。A 在私有返回区生成了对应治理记录后校验通过；B 正式落库时应保存该专用治理对象。
- Tmall 六组候选 CSV 仍保存通用 `item.htm`，完整产品级 URL 仅在 `partition_v2/evidence.json` 中。正式发布应统一为单一受保护来源字段，避免两个索引口径漂移。

## Git 与隐私边界

Git 仅记录本报告、逐 Case/逐产品组决定和无敏感验证摘要。私有 ZIP、图片、评论正文、评论 ID 全量映射、人物原始路径与人物对应关系均不进入 Git 或 Git LFS。本分支不创建 PR，不合并 `main`。
