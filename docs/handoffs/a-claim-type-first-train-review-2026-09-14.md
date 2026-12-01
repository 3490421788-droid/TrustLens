# A：首训宣称类型合同与60条文本草稿审核

> 历史 v2 交接，已被 2026-09-15 v3 定向复验清单替代。原 `time_promise`、36/12/12 与 test 可见性只用于解释 A 的整改来源，不再是当前提案。

待审标注文件已上传成功：比赛数据下载（私有分享链接已移除）。文件claim_type_first_train_60_draft_2026-09-14_v2.jsonl，38001bytes，SHA-256 7fd5cb3e7e7963a8d228da09ab88d4bbf4ecd749e3e4a837b09351981ea5c466；上传前同名为空，哈希已核对，回读名称/大小/父目录/MIME通过，未改共享。此轮是JSONL待审文件，不是ZIP；未上传v1，v1本地留存但已被v2替代，不作为审核基线。完整代码基线由B最终回传本轮提交SHA。

目的：先解锁B-TRAIN-60小型文本分类训练冒烟，不等待完整多模态真假金标准，但绝不借用人脸internal_unlabeled_preparation批准去启动训练。本包为新任务，训练授权、类型标签、分组切分需独立裁决。不是300案例正式训练完成，也不支撑泛化宣传。

## 独立审核对象

模型候选沿用项目MacBERT，做五标签多标签宣称类型分类；不学习case normal/manipulated，也不判断宣称医学真实性。原EvaluationGroundTruth的真假/Claim支持性合同不直接改作类型标签。本任务标签须按下列新定义单独审核：

| 标签 | 语言类别定义 | 排除或重叠 |
|---|---|---|
| efficacy | 具体皮肤护理作用或外观改善描述 | 不据文字认定功效真实；泛指“效果/满意”不自动加此类 |
| absolute | 无例外、必然、完全保证、百分百等绝对化承诺 | 不等于欺骗真值 |
| time_promise | 指定时间内起效/变化的承诺 | 不等于承诺可实现 |
| medical | 疾病治疗、替代药物或医疗/临床主体语境 | 可与专家背书重叠；区分普通“专家”与医疗主体 |
| endorsement | 专家、机构或专业主体推荐/背书 | 医疗主体同时标medical；不据文本证明背书存在 |

全零向量只表示这五类均未出现，不命名为normal、真实或安全。目标span按Python Unicode字符偏移覆盖整句。类别之间可重叠，禁止为凑单类强行互斥。

60句为本轮新撰全合成单句，无图片、真人、账号行为或外部正文；10个拟recipe组，36/12/12仅切分提案，split_frozen=false。具体文本及所有proposed_labels请逐句复核，当前approved_labels=null、review=draft、training_authorized=false、license review pending。制作者不得兼同条独立审核人，不预填批准日期/SHA。

请审核：60句五标签标注（含10句全零对照及多标签重叠）、目标偏移、文本SHA、合成来源/许可及拟分组；检查跨组相近表述和模板泄漏，必要时合并约束组或改切分。独立test标签审核与训练开发人员隔离；测试集不选阈值、不调参。小样本仅支持管线冒烟，不是正式盲测基准。

请分别回传：类型定义/标签审核裁决、分组切分裁决、具体冻结字节SHA绑定的supervised_claim_type_training_smoke用途授权。若仅工具或草稿PASS但无用途批准，不启动训练。修改后的标注文件需另存版本和外层SHA，不能重算草稿receipt后自称批准。

## 工程前置（本端负责，未假称已完）

configs/experiments/claim_type_first_train.draft.json已给出候选seed/max-length/epochs/batch/lr；training_enabled=false。模型完整revision/权重哈希/许可审核、数据及标注/切分/用途审核SHA、实际运行环境仍null/未测；待批准后冻结。首训runner还需完成分词、损失/验证、UTF8日志、断点恢复及失败产物合同；先两条获批样本冒烟，不直接全量。阈值校准只用validation，test不参与开发，暂不开正式指标。

独立类型标注不能反向扩大人脸、评论、图像mask或case真假用途。原人脸40Case与所有private receipt不改；正式Manifest仍新增0。请勿把本准备包当作已训练模型或公开测试数据包。
