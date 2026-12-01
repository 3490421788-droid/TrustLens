# 首训 v3 开发集与盲测隔离整改

依据A `bb646c02ca2e1a662a75eb7e7124f01f95e62aed`，v2逐条内容PASS_WITH_NOTES但总体CHANGES_REQUESTED：枚举冲突、同六槽模板跨split、test正文/标签向训练开发者暴露、来源许可与用途不完整。报告、验证日志及P1/P2清单已fetch并归档。

v3选择技术路线既有`time_bound`为唯一时间类枚举并同步活跃生成器、配置、测试和盲测协议。原60条全部降级为`development_pipeline_smoke`：只有development，无test/可信validation/split冻结/阈值选择/模型优劣/泛化声明。标签统计不变，仍为草稿且training_authorized=false；不把A对v2内容检查自动迁为v3批准。

逐行补齐模板族、团队创建且Codex代理辅助的全合成来源、无外部文本复制、成员B作者责任及不得自审；执行会话未暴露精确模型ID，因此如实null并记录状态，未猜造。依据用户先前明确的项目数据许可，允许用途保守限于A批准后的内部监督管线冒烟、带合成披露的非指标比赛测试/演示；public redistribution=false，仍待独立范围审核。

v3 `/path/to/workspace/private_intake/claim_type_development_pipeline_smoke_60_2026-09-15_v3.jsonl`，60行/94573bytes，SHA `3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140`。用`xb`新建不覆盖v1/v2。Drive ID `11IXVspkdMEI8IfH7S-9QiFrOk2QDvngB`，上传前同名为空，上传及名称/大小/MIME/父目录回读通过，未改共享。

独立盲测不由训练开发者造完后自称盲测。本轮只建立协议与请求：非训练开发者创建、独立审核人私存答案；在模型、训练数据、阈值和预测命令冻结前，不向B返回正文、标签、分布或配方；之后只释输入，B提交预测后一次评分。校验器拒绝开发者请求中出现text/labels/answer key等字段。当前没有盲测材料，状态`AWAITING_NON_DEVELOPER_BLIND_SET`，不虚报完成。

专项3 passed，盲测协议校验passed；全仓894 passed/1 xfailed（短basetemp，91.61s），Ruff check/format、diff check、Git LFS、库存总账574引用/567原始SHA及摘要write/check通过。训练配置仍disabled，未训练、未下载权重、未计算指标、未新增正式Manifest或改人脸范围。A定向复验清单为`docs/handoffs/a-claim-type-development-v3-retest-2026-09-15.md`；模型资产/许可与runner仍为后续本端前置。
