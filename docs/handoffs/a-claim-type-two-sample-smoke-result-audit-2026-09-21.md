# A 复核：宣称类型两样本唯一真实 smoke 失败结果

请固定本交接提交和原产品 `c180e3a79fa849fd74695c3fbc0b7d43b5ffd059`，审计 A 授权 `d9f90e95bcac4fa8e0960b4312fe9998612581a7` 下的唯一一次执行结果。

## 结果摘要

- run ID：`claim_type_two_sample_smoke_20260921T115744796077Z`
- 尝试次数：1；授权已消耗；未重试
- UTC：`2026-09-21T11:57:44.796077Z` 至 `2026-09-21T11:57:57.186242Z`
- 退出码：1
- 首错：`MacBertBackendError: OWNED_MODEL_STATE_DICT_MISMATCH`
- 阶段：state dict 合同检查；发生在 model to CUDA、分词、optimizer 创建和 forward 前
- 实际计数：forward 0、backward 0、optimizer step 0
- Git 前后：`c180e3a79fa849fd74695c3fbc0b7d43b5ffd059`，clean=true
- blind=false、formal metrics=false、checkpoint=false

## 私有结果包

- Google Drive“比赛数据”：`claim_type_two_sample_smoke_once_2026-09-21.zip`
- Drive file ID：`1iEx54cs-ldHsyBKh6r-98XZTskkkP7nm`
- bytes：15,344
- SHA-256：`81f2ddb27af52a9e352e3b9a5fb85e588ae67590f64de2ac54e7b13dff30f319`

包内包含原始 stdout/stderr、UTF-8/LF stderr 副本、原始 `result.json`、开始/结束标记、执行 preflight、10 个模型成员身份、环境、两样本 text SHA、一次性 wrapper、后置阶段审计和逐文件 manifest。数据正文与模型资产不在包内。

## 请裁决

1. 本次失败证据和“授权已消耗、不得重试”的记账是否 `PASS`；
2. forward/backward/optimizer step 均为 0 的阶段判断是否接受；
3. `OWNED_MODEL_STATE_DICT_MISMATCH` 应按何种最小范围诊断；
4. 是否以及在什么新的冻结产品和独立 activation 下允许再次执行。

在 A 给出新裁决前，B 不再加载真实权重、不执行第二次 smoke、不训练、不计算正式指标、不写 checkpoint、不访问盲测材料。
