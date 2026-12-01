# 人脸受限准入计划准备

已实现 `scripts/prepare_face_admission_plan.py`：合并 A 前次 40 行裁决与五 Case 终验，拒绝重复 Case、人物组变化、非受限批准、标签越界、无时区时间与非 train split。

实际冻结裁决合并结果：40 Case、31 person_group、35 个保留已批准 train、5 个提出 train 但批准待办。没有代填 A split 批准；没有修改正式 Manifest。隐私派生图不能作为正常/篡改真值或正式指标。

逐 Case 私有计划：`/path/to/workspace/private_intake/face_restricted_admission_plan_2026-09-14_v1.json`。本轮未上传该计划、未发送新增 A 审核请求。后续应先核验 40 Case 最终发布路径与载荷，再制作单独准入包供 A 审核五个 split 及落库合同。

专项回归 6 passed，Ruff import 与 format 通过。此结果只证明计划合并工具和裁决字段校验，不替代发布载荷验证或正式准入。
