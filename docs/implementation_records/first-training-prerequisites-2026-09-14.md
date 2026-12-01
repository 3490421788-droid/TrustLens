# 首训前置优先收口：宣称类型草稿

按用户“尽快开始训练”要求后置录屏，沿用项目B-TRAIN-60/MacBERT固定标签路线。首先准备宣称类型小型训练冒烟，不把候选整体真假标签或人脸无标签许可升级为监督授权；此方案仍需A审核新任务标签/用途，不等同正式300案例训练就绪。

完成60条新撰全合成单句/10拟recipe组、5标签多标签草稿和10条全零对照；只标语言类型，不推断功效真实性、欺骗、医疗结论。偏移/唯一ID/文本SHA/组不跨拟split及36-12-12计数通过专项。标签均draft/approved_labels=null，许可待审、training_authorized=false、split_frozen=false；不存在自动批准。合成生成配方入Git，不含第三方正文、原私有图片或真人信息；独立标注JSONL保存在仓库外。

v2文件38001bytes，SHA7fd5cb3e7e7963a8d228da09ab88d4bbf4ecd749e3e4a837b09351981ea5c466，Drive ID1RaekznShDuqFGoNcN-SEETyzU0HAnhSF，比赛数据上传回读成功。v1只留本地，不覆盖/删历史，不交A。v2完善医疗主体与背书的多标签重叠，所有提案仍待独立复核。

disabled训练配置给出候选seed/长度/epochs/batch/lr，模型revision/资产/许可、批准数据/标签/切分/用途SHA和实际环境不补造。MODEL_MANIFEST确认MacBERT仍optional、底座/微调数据未冻结。还需完成训练runner（分词、损失、validation、日志、断点恢复及失败合同）、模型冻结、独立标注/切分/用途审核及两条获批样本冒烟。本轮未启动训练、下载权重、运行服务器、计算指标、公开或新增正式Manifest；不把草稿计数作为批准训练集。

Ruff check/format通过；draft专项通过。A清单docs/handoffs/a-claim-type-first-train-review-2026-09-14.md明确三个独立裁决及不泄漏test要求。原人脸门禁/registry/治理/回执不改。未创建PR、未合并main。
