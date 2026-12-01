# 本端独立任务：评论阈值离线诊断（2026-09-13）

任务：B-BASELINE-01/B-REVIEW-01 的评测工具准备，不依赖 A 事务复验或服务器。基于集成 `15012f3fb124edb67ec99404efa0301306d9df00` 开发，未修改待复验 Adapter 与正式运行配置。

## 运行

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' scripts/diagnose_review_thresholds.py `
  --scores tests/fixtures/review_threshold_scores.jsonl `
  --output artifacts/review_threshold_contract_smoke_2026-09-13.json
```

重复执行需显式 `--overwrite`。可重复传入 `--threshold 0.5` 构造候选网格，`--max-validation-fpr` 默认 0.1，只是可配置诊断约束，不是获批业务阈值。无需安装模型、联网或启动应用。

## 输入合同

UTF-8/带 BOM JSONL，每行一个评论集合级 score 观测；不是逐评论/逐簇真实性金标准。

| 字段 | 内容 |
|---|---|
| schema_version | 1.0 |
| sample_id / group_id | 样本 ID / 同源或派生组 ID；样本不可重复，来源组不可跨 validation/test |
| split | validation 或 test；不接受 train 与盲测调参输入 |
| source_domain | synthetic 或 real，仅描述来源，不证明授权与标签质量 |
| diagnostic_label | normal、anomalous 或 indeterminate，明确是候选诊断标签 |
| cohort | routine、normal_promotion 或 other；促销负例必须为 normal |
| score | [0,1] 有限数值；不可用分数写 null，不得把失败/degraded/insufficient 伪装成 0 |
| model_revision / score_version / dataset_version | 所有输入必须使用相同冻结版本 |

最多读 64 MiB；解析与 SHA 使用同一份字节快照。输出只保留汇总，不输出评论原文、样本 ID 或本地输入路径。已有输出默认不覆盖，错误输入不触碰旧输出，不允许覆盖输入文件或它的父目录。

## 选择与误报边界

只在 validation 扫描阈值，比较采用 `score >= threshold`。必须有正常/异常两类有效分数、正常促销负例，且确定标签的 validation 分数覆盖率为 100%；总体与正常促销 FPR 都不得超过约束，否则候选为空。相同时按召回率优先、FPR 更低、阈值更高决定，重复网格去重。

选定后仅以该阈值汇总 test，不扫描 test 阈值，不依 test 误报倒推候选。总体、正常促销和来源域单列。缺分数作为 abstention，不计 TN；indeterminate 不按正常标签计算。FPR/recall 的分母为有分数的确定标签集合，同时报告覆盖率、abstention、缺分数正常数和全正常集合的 flag rate。空分母输出 null，不伪装 0% 误报。

输出永久标记 `formal_metric_status=blocked`、`runtime_threshold_changed=false`。本工具不批准 EvaluationGroundTruth、不修改 Agent 配置、不证明账号协同行为、不证明真实域效果。正式评测还需经授权与独立审核的固定开发集、来源隔离测试、样本规模/分布/置信区间及阈值版本冻结。

## 本机验证

- 27 个专项通过：泄漏、重复样本、混合模型/score/数据版本、NaN/Inf/越界/布尔输入、缺类/促销集合、空网格/不可行约束、覆盖率、证据不足、空分母、阈值相等/确定性、test 不参与调参、BOM/输入哈希、CLI 旧输出保护。
- 两个源文件 mypy 通过，全仓 Ruff 通过。
- 实际离线 CLI 冒烟通过：六条手写合成分数，候选 0.5 仅用于合同核对，不是模型实测阈值。
- 输入 SHA-256：`c93beea74f604ff7b50b236534659fc9d41a228db589d99eff9b5f937aca99d5`；本地汇总 JSON SHA-256：`fee494051ecae51ad868b1458a4c19378e7db57d838e9248c9a4474e0a457ba5`。

本轮全仓实际回归：649 passed、1 xfailed（延期 P2）。六条 fixture 不进入正式 Manifest，不算新增真实数据或批准金标准。待 A 两项事务复验状态不变；服务器与延期 P2 不在本轮范围。
