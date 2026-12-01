# 人脸冻结准入计划 v2

全仓回归824 passed/1 xfailed/1 warning；随后补充冻结CSV指纹测试，专项9 passed。xfail为延期P2，warning为既有Windows GBK help子进程输出读取。未声称两者已经整改。

新增 `python -m scripts.freeze_face_admission_plan`，从私有历史v1与A精确五条split裁决生成独立v2，不覆盖原计划，不执行正式落库。

实际输出 `/path/to/workspace/private_intake/face_restricted_admission_plan_2026-09-14_v2.json`：40 Case、31人物组、40 train split冻结、批准待办0。审核SHA为a197332d879672a1ed1c70b68fb669ec816c8d94。五条新增split批准单独记录审核来源与用途限制，保留原allowed_uses/forbidden_uses，不用新裁决扩张旧用途。

工具拒绝重复/缺失/替换批准、人物组变化、非train/未冻结split、指标资格或标签越界、无时区/早于前审的时间、缺少用途限制；既有35条也要求train已冻结。全部indeterminate/weak、formal_admission=false、formal_metric_eligible=false。

现有DatasetManifest可接受indeterminate文本标签，但没有直接承载上述弱标签用途限制的字段，因此本轮不把私有计划写进正式Manifest。下一步需以受控私有数据准备流程承载治理sidecar，校验发布覆盖、Case合同、来源哈希、人物组与数据/GT门禁；不能把数据结构校验当成指标真值批准。正式新增0、不启动训练、不创建PR或合并main。

CLI另校验A原始裁决CSV的UTF-8无BOM/LF规范化文本SHA，防止替换文件仍声称来自固定审核提交。专项9 passed、Ruff通过。新版计划仅私有落盘；本轮未再次上传或要求A重审已批准split。
