# A：宣称类型训练 runner 合同独立复核

请固定 B 最终回传的完整产品 SHA，独立审本轮 runner 合同工具和 MacBERT-base 候选资产/许可锁；不扩张 v3 数据用途，不创建盲测集，不授权真实开训。

## 审核对象

- `scripts/run_claim_type_training.py`
- `tests/test_claim_training_runner.py`
- `docs/implementation_records/claim-type-training-runner-contract-2026-09-15.md`
- `models/member-b-claim-training-model.candidate.lock.json`
- `scripts/validate_claim_training_model_snapshot.py`
- `tests/test_claim_training_model_snapshot.py`
- `docs/implementation_records/claim-type-model-freeze-2026-09-15.md`

## 必验正向场景

1. 合同探针成功后只出现完整原子 run 目录，含 UTF-8/LF 日志、空 predictions、非正式 metrics、checkpoint、SUCCESS 和带逐文件 SHA 的 run manifest。
2. 指定中断后发布完整失败目录，FAILURE 指向已登记 checkpoint；用新 run ID 和相同兼容合同可从下一 epoch 继续。
3. 结果必须同时声明 `model_training_performed=false` 和 `formal_metrics=false`。

## 必验负向场景

1. 训练开关、正式指标或执行状态扩张；配置未知/缺失字段、类型漂移、CRLF/非 UTF-8。
2. 脏工作树、浮动/缺失 Git SHA、模型 revision、资产/数据哈希或许可审查 SHA。
3. 数据或模型资产在启动前篡改、符号链接输入、已有目标覆盖、重复 run claim。
4. 恢复来源的 FAILURE/manifest 字段扩张或删除、run ID 漂移、兼容合同变化、checkpoint 未登记。
5. 恢复目录添加/删除任意成员，或篡改 stdout、配置、快照、checkpoint、FAILURE 等任一已登记文件。

## 模型候选锁专项

请从官方固定 revision 独立下载最小 PyTorch 集合并复核 10 个精确成员、大小与 SHA-256。确认 GitHub 代码仓库固定 commit 的 Apache-2.0 LICENSE、HF 固定 revision 模型卡的 `apache-2.0` 声明，并单独裁决：

1. 内部 `supervised_claim_type_training_smoke` 是否允许使用该底座；
2. 上游未公开且无法独立复核的预训练语料是否需要继续作为非阻塞限制记录；
3. 权重是否继续禁止进入 Git/LFS 和提交 ZIP；
4. 许可 PASS 是否仅关闭模型候选门禁，而不自动授权 runner/数据/执行开关。

请分别回传 runner 与模型候选的 `PASS` 或 `CHANGES_REQUESTED`、完整 A 审核 SHA、原子发布/失败恢复/权限边界三项裁决、模型许可裁决及独立负向探针结果。即使两项 PASS，真实 MacBERT backend、两样本运行冒烟和 execution activation 仍未完成，训练继续 NOT_AUTHORIZED。

B 本机基线：runner 专项 9 passed、模型锁专项 6 passed、相关联合专项 43 passed、Python 全仓 917 passed/1 xfailed/1 个既有 Windows GBK warning；Ruff check/format、diff check、Git LFS 与总账 write/check 必须在最终提交继续通过。
