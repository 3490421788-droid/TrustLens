# 人脸隐私整改收口记录（2026-09-14）

A 在 `ec3d38ad3d8fc254ec8b99fd94ee622783c48135` 留下的五个未通过 Case 已收到用户覆盖修改。本端对全部 10 张入包图片做原尺寸检查：先前可识别第三人、相框人脸、机构文字和背景资料不再暴露；实心遮挡边缘仅影响观感，不改变隐私准入判断。

新增构建器 `scripts/prepare_face_reaudit_closure_delta.py` 和独立校验器 `scripts/validate_face_reaudit_closure_delta.py`。第一次构建在第 10 张图发现 ICC 残留后失败关闭，失败目录保留为过程证据；构建器改为编码前清空图像信息，正式 v4 包专项验证与 Ruff 均通过。

私有 delta 位于 `/path/to/workspace/private_intake/face_reaudit_closure_delta_2026-09-14_v4`，交接 ZIP 位于 `/path/to/workspace/private_intake/a_reaudit_face_closure_2026-09-14_v4/`。ZIP SHA-256 为 `b8eb950edf199cf2856706d6276b96715451227ce1ae08693e5ca37788e84fd6`，30,046,167 bytes，已上传 Google Drive“比赛数据”并按文件 ID 回读。完整审核入口见[人脸五 Case 隐私整改终验](../handoffs/a-face-closure-reaudit-2026-09-14.md)。

边界保持：本端只声明 `ready_for_A_reaudit`，不代替 A 独立裁决；五 Case 仍为 `indeterminate/weak`，正式 Manifest 增量为 0，不冻结新 split。
