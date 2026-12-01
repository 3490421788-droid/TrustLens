# INT-M2 Demo 预跑快照安全审计

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 目标：在真实快照进入现场演示或录屏前，机器检查工程完整性、运行身份、敏感信息与效果表述边界。

## 新增门禁

`scripts/audit_demo_snapshot.py` 调用既有评测就绪度逻辑验证 Run、Evidence、Report、引用及 Artifact SHA-256，并增加以下检查：

1. `runtime_profile=local_fallback`，拒绝把 fixture 当真实模型运行。
2. 预期八模块全部 completed。
3. 所有模块 `fallback_used=false`。
4. Evidence 生产者不得为 `demo_fixture`。
5. JSON 不得包含绝对 Windows/POSIX 路径、`private_intake`、凭据字段或疑似令牌值；报告只返回 JSON 路径与原因，不回显敏感值。
6. 没有获批 GroundTruth 时所有正式效果指标必须继续 blocked。
7. 输出四条现场必须披露的边界，避免把预跑称为实时推理或把未校准分数称为概率。

## 真实快照结果

- 输入：`artifacts/int_m2_http_envfile_real_2026-09-11.json`
- 快照 SHA-256：`b863b6d48ec1d1b6b4e675079f5b4ed6c95e79a8ce70aaff2e92c0b70ba9f693`
- Run：`run_9917ef9cffcd4f9a9bcb83aee428a6ac`
- 结果：`passed`，失败检查 0，敏感发现 0。
- 规模：8 模块、8 Evidence、14 Artifact；8 条 Evidence 均未校准。
- 正式指标：保持 blocked；工程通过不等于检测准确率通过。

审计报告保存在 Git 忽略的 `artifacts/int_m2_demo_snapshot_audit_2026-09-11.json`，不提交真实运行产物。

## 验证

- 专项正/负路径覆盖相对 Artifact、绝对路径、凭据、私有目录、fallback 与 fixture 拒绝。
- Demo 与评测专项测试、Ruff、format 和 Mypy 通过。
