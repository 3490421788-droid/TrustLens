# INT-M2 评测就绪度入口记录（2026-09-11）

## 目标

在不把合成 smoke、单一正类或弱掩码包装成效果证明的前提下，为已保存的 HTTP Run/Evidence/Report 建立可重复评测入口，并明确正式效果指标的开放条件。

## 实现

- 新增 `src/evaluation/readiness.py`：严格加载 DatasetManifest、Run、Evidence 与 Report，校验模块和报告引用，逐个核验 Evidence Artifact 的存在性与 SHA-256。
- 新增 `scripts/evaluate_evidence_runs.py`：接收数据 Manifest、数据根、一个或多个 HTTP 快照、运行时 Artifact 根，以原子发布事务写出 JSON 报告。
- 工程指标只报告模块状态、耗时、fallback 数量、Evidence/Artifact 数量、关系分布和附件完整性。
- 效果指标采用门禁：类别不完整、无独立 test、只有弱掩码、没有真实域样本或没有逐 Claim/评论金标准时，指标标为 `blocked` 并保持 `null`。
- 修正 `.env.example` 中旧变量名 `TRUSTLENS_PROFILE` 为实际生效的 `TRUSTLENS_RUNTIME_PROFILE`。

## 真实快照结果

输入为 2026-09-11 八模块 HTTP 快照 `run_2d366bd28a0a46658edb27521f28fc8c`：

- Run 状态 `completed`，8 个模块，8 份 Evidence，14 个 Artifact；
- 总耗时 340702 ms，fallback 模块数 0；
- Run/Evidence/Report 合同和交叉引用通过；
- 14 个 Artifact 全部存在且 SHA-256 一致，工程可靠性 `passed`。

该结论只证明工程链路与证据附件闭合，不是检测准确率。

## 数据门禁结果

当前正式 Manifest 含 12 条 `smoke_v1`：全部位于 validation、全部为 `manipulated`、全部来自全合成图对，12 份掩码均为 `weak_polygon_v1` 且待成员 A 独立审核。因此：

- case 分类准确率：`blocked`，缺正常类与独立 test；
- Pixel IoU/F1：`blocked`，弱多边形明确不适合作逐像素金标准；
- 真实美妆域泛化：`blocked`，缺合法授权的真实域独立测试样本；
- 宣称核验准确率：`blocked`，缺逐 Claim 结论、依据版本和关系复核；
- 评论真实性准确率：`blocked`，当前评论只用于全合成联调。

输出保存在 Git 忽略的 `artifacts/int_m2_evaluation_readiness_2026-09-11.json`。模型权重、真实素材与运行产物均未进入 Git。

## 下一步

1. 将已通过独立审核的真实 normal/manipulated 数据建立来源隔离的 test 切分。
2. 产出少量经双人审核的逐像素金标准掩码，继续保留 weak mask 仅作定性定位。
3. 为 Claim 与评论簇增加版本化金标准合同，再开放对应准确率指标。

## 后续收口

本日已新增独立 `EvaluationGroundTruth 1.0` 合同和确定性 JSON Schema，并实现 `scripts/validate_evaluation_ground_truth.py`。它强制创建者与审核者分离、weak polygon 不得用于像素指标、pixel gold 必须批准、可判定评论标签必须有账号行为依据，并将所有标签目标与 Manifest/Case/掩码哈希交叉校验。该合同已就绪，但当前 smoke 数据尚未创建或批准任何正式金标准记录，因此上述五类效果门禁状态不变。

评测入口现支持可选 `--ground-truth`：只消费验证状态为 `passed` 的正式标签统计，并只按独立 test 中的获批标签解锁分类、像素、宣称或评论内部指标。仅有 Manifest 标签不再足以解锁；真实域泛化声明始终保留更高的数据规模与分布门禁。
