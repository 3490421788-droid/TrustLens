# A 私有人脸落库合同独立复核

状态：REVIEW，需用户转交A；不重审已批准图片隐私或五个split。本轮不发送外部消息，不创建新A任务。

冻结代码基线：`integration/INT-M2-UNIFIED@a23c5b68509ee66cdecfada7d5fc7898b6421d45`。

文字合同补包已成功上传“比赛数据”并回读名称/大小/父目录：

- a_face_dataset_contract_2026-09-14_v1.zip（私有分享链接已移除）
- 84,202 bytes，SHA-256 `e8b1f46721e142f0fbb4d6dc19285c0dafd9de9b0af0f9cd8a4081998a3bd294`。
- 84受管载荷+外层回执，CRC通过；40份source Case JSON、40份canonical Case、manifest/governance/receipt及README。**不含图片，不是完整数据ZIP**。没有改变共享权限。

## 复核要求

1. 验ZIP SHA/CRC/回执/成员集合。source_case_json的输入SHA须与A此前实际审过的包核对，不能仅自洽就视为来源获批。
2. 对照40份source/canonical JSON：原文、评论、图片角色/引用不变；11个Case已知整改metadata扩展原值完整移到sidecar，未知字段不能静默丢弃。历史review_status不能当作当前裁决。
3. 复用先前已审图片按CaseImage SHA补全prepared_text；012/016/018须使用已通过的metadata-release PNG，不使用敏感输入JPG。不能把冻结相机输入和发布派生SHA混用。
4. 在上述代码基线仓库根运行 `python -m scripts.validate_private_face_dataset <prepared_text>`；应为40 Case/96图/31人物组、标准错误警告0、发布blocker0。文本按实际ZIP字节保存，canonical Case为UTF-8/LF，不自动换行规范化。
5. 审新工具与负向场景：缺sidecar、重新计算checksum后扩张用途、指标资格越界、源Case变更、图哈希变更和Windows换行；stage必须prepared_not_formally_admitted。内嵌回执是完整性检查，不是独立审批签名，不能据此自动落库/训练。
6. 40Case全部indeterminate/weak/train冻结；013/020隐私派生不得作为正常真值。五项正式指标readiness保持blocked。正式准入另走受控提交/数据GT门禁，本项复核不创建PR、不合并main、不改正式Manifest。

本端最终831 passed/1 xfailed/1 warning，Ruff通过；warning是既有GBK help输出读取，xfail是延期P2，不作为数据效果证明。v1失败准备集不可使用；完整私有v2路径 `/path/to/workspace/private_intake/face_restricted_dataset_prepared_2026-09-14_v2`。本轮未对A前次批准作任何退回或扩权。
