# 宣称类型训练 runner 合同实现记录

## 范围

本轮只实现 `B-TRAIN-60` 的非训练合同探针，不加载或训练模型，不产生预测或正式指标，不改变现有 disabled 训练配置。真实 MacBERT backend、模型资产许可冻结、两样本真实运行与 execution activation 仍是独立门禁。

## 已闭合边界

1. 配置必须为 UTF-8/LF、精确字段集合和精确类型；用途固定为 `training_contract_smoke`。
2. 只允许 `CONTRACT_TEST_ONLY`、`training.enabled=false`、`formal_metrics_enabled=false`，任何权限扩张均拒绝。
3. Git SHA、数据 SHA、模型资产 SHA 和许可审查 SHA 必填；数据角色仅允许 `development_pipeline_smoke`。
4. 配置、数据和模型资产先读取为 owned bytes，后端只消费 run 内冻结快照，避免校验后重读可变源路径。
5. run ID 排他 claim；目标存在时拒绝覆盖。成功和失败目录均在 staging 完整形成后原子发布。
6. 失败写 `FAILURE.json`、checkpoint 与 `run_manifest.json`；续跑必须使用新 run ID，且前序完整成员集合、逐文件 SHA、回执 schema、运行身份和兼容指纹全部一致。
7. stdout/stderr/JSON/JSONL 均用 UTF-8/LF；成功明确写 `model_training_performed=false`、`formal_metrics=false`。

## 本地验证

- 专项：`9 passed`
- 相关训练/模型/总账联合专项：`43 passed`
- Python 全仓：`917 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题，与本轮路径无关
- Ruff check：通过
- Ruff format：通过
- `git diff --check`：通过

专项覆盖成功、失败、断点续跑、禁止覆盖、配置扩张、训练/指标越权、数据/模型篡改、恢复回执扩张和任意已登记产物篡改。
