# 受控私有人脸落库候选 v1

前置合同审核 A `8a4c4f07c36b008f09974f0cb263414c8439fbe9` PASS/DONE；其被审产品仍 `9595f9e22718a2eaa17cc4a4611ffb458523bb7b`。本轮新增落库候选工具不冒用该合同 PASS 作为自身审核。

`prepare_private_face_release` 从当次校验器返回的 owned bytes 复制到仓库外独立新目录；已有目标拒绝覆盖、源目标重叠及仓库内目标拒绝。源数据、复制后的 data root 和最终 wrapper 均复核身份/精确集合/字节，所有复制载荷与同一源快照一致。候选 wrapper 精确为 179 数据文件 + 1 回执；回执不放进 dataset 根。

外层回执由固定合同审核 SHA、独立冻结计划、受管字节重建，完整固定用途边界不从可变 receipt 读取授权。`--verify-only` 重新跑独立合同门禁并重建外层回执，比较完整 UTF-8/LF 字节、所有路径/大小/SHA、metadata 状态和精确成员；重新计算或修改回执不能扩大许可。验证的 dataset snapshot 与 wrapper snapshot 逐字节绑定，成功前两快照最终身份复核。

输出状态 `private_release_candidate_pending_tool_review`；`consumer_authorized=false`、`formal_metric_eligible=false`、`training_started=false`、`formal_new_cases=0`。全部 indeterminate/weak、train 冻结、governance 原字节不变。它不是系统 CaseRepository 正式导入或训练消费入口，不将 weak 标签变 normal/tampered。

实际私有目录 `/path/to/workspace/private_intake/face_restricted_release_candidate_2026-09-14_v1`：40 Case/96 图/31 组/180 文件，独立 `--verify-only` 通过。回执 33,544 bytes，SHA `d65c218e5d57651ca60c0a85e7400156f662e86e300444a4330a09c5f8aaa466`；原 prepared v3 与审核原图均未覆盖。J 盘检查有充分空间，未使用 C 盘存放长期私有候选。

新回归涵盖正向保留用途/治理、已有输出不覆盖、版本路径边界、Case/图片/三 metadata 复制中修改、完成回执替换，以及 consumer/metric/review/version/files 回执扩张拒绝。Ruff/diff/LFS 通过，完整回归结果见最终交接清单。

最终全仓878 passed/1 xfailed（PYTHONUTF8=1，无warning；不声明既有GBK问题已代码修复）。产品冻结 `bb36fcf7d7ee42491c57c124367726eac4932ec4`。文字ZIP上传并回读10,371bytes、MIME与比赛数据父目录一致，SHA `86f60e51348021614ab761e2d1a29ff0bb4e2ecb0106a9154eb2961345f4ecd8`；[A新工具清单](../handoffs/a-private-face-release-candidate-2026-09-14.md)待用户转交。仅新工具审阅，不重复已审数据。

最终新增落库专项14 passed（39.49s），Git LFS再次通过。暂停点为用户转交新工具复核，不是额度耗尽；未经独立审阅不接入消费或启动训练。

失败候选目录留调查，不以 receipt 存在判断成功，后续必须 `--verify-only` 且等待新工具独立审阅。提交仅源码/测试/说明/摘要，不把 180 个私有文件写进 Git/LFS；A 可复用前轮已经完整重建的 40/96 实物，不重传数百 MB，不重审已批准的隐私/许可/train。
