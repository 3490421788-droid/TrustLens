# A 独立复核 B-STRESS-01 本机压力证据

- 私有包：`b_stress_01_review_handoff_2026-09-12.zip`
- ZIP SHA-256：`23c993dc45d8dc1e076ee01de58c73326289491a91e8f3e6a824a1168b46fef3`
- 结论：`PASS_WITH_NOTES`
- 阻塞问题：0
- 非阻塞备注：1

## 通过项

1. 官方审计器返回 `status=passed`、27 份证据、29 个 ZIP 成员；成员集合、CRC、大小和 SHA-256 全部通过，包内无模型权重、原始 Case、图片或评论。
2. A 从 20 份原始 Run JSON 重新构造 `Run`，调用同一确定性汇总函数重建报告；移除非业务字段 `generated_at` 后，与包内 `summary_20.json` 逐字段完全一致。
3. 20 个 Run 属于同一配置指纹，均为 `completed`，失败率 `0`、fallback 率 `0`；总链 P50 `247974.0 ms`、P95 `299381.7 ms`。
4. 跨模态模块 P50 `89009.5 ms`、P95 `139956.0 ms`、最大 `228990 ms`，是主要长尾来源。
5. AIDE before/after 和 1000 评论报告均自报 `20/20`、零失败、单一输出指纹，首尾输出一致；评论链 P50 `2442.164 ms`、P95 `2504.6432 ms`。
6. `evaluation_readiness_20.json` 继续把分类准确率、像素定位、Claim 准确率、评论真实性和域泛化全部标为 `blocked`，`reported_detection_accuracy` 与 `reported_pixel_iou` 为 `null`。工程稳定性没有被写成检测效果。

## 非阻塞备注 P2

三份独立模型稳定性 JSON 只保存 min/mean/P50/P95/max、首尾输出和指纹数量，没有保存 20 轮逐次延迟及逐次输出指纹。因此 A 可以核对报告内部一致性和生成代码，但不能仅凭交接包独立重算这三组 P50/P95。建议后续稳定性报告附确定性 `iterations[]`（序号、延迟、输出指纹、成功/失败），以便跨机审计；本备注不推翻本次本机工程稳定性结论。

## 实测入口

```powershell
python scripts/audit_stress_review_handoff.py b_stress_01_review_handoff_2026-09-12.zip
```

另使用 `build_run_performance_report(records, minimum_runs=20)` 对包内 20 份 Run 进行了独立复算，结果 `summary_exact=True`。私有压力包及解压内容未进入 Git/Git LFS。
