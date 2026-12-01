# 人脸最终载荷发布核验

使用 `python -m scripts.audit_face_admission_payload`（仓库根目录运行）。覆盖优先级：metadata release delta、closure v4、admission v2、旧人脸、首批人脸。

初次实际核验：40 Case、96 图，哈希和解码全部通过；19 图带 EXIF 或 ICC。ICC 为色彩信息，不直接判隐私失败。递归调用现有 release image 门禁，012/016/018 的 6 图为 sensitive_exif；顶层无 GPS 不能替代嵌套审计。

`python -m scripts.prepare_face_metadata_release_delta` 生成独立私有覆盖，不改审核原文件。核验输入引用 SHA、处理前后原文件一致性、输出 SHA、输出解码和发布门禁；操作为 EXIF 方向规范化、RGB 转换、去元数据、无缩放。方向规范化后的 RGB 像素与输出逐字节一致。去除 ICC 可能影响色彩管理呈现，不声称显示色彩完全不变；新派生须 A 独立复核。

私有输出：`/path/to/workspace/private_intake/face_metadata_release_delta_2026-09-14_v1/`；receipt.json 保存六组输入/输出哈希。全体叠加复核 40 Case/96 图、发布 blocker 0。正式 Manifest 新增 0；indeterminate/weak 不变，五个 split 保持批准待办。本轮尚未上传派生包或发出新增审核请求。

工具专项 17 passed（含计划合并及敏感EXIF派生测试）；发布派生实际六图逐像素核验通过。最终全仓813 passed/1 xfailed/1 warning，Ruff/LFS/总账/库存回执/diff门禁通过。不得作为模型效果或正式准入证明。
