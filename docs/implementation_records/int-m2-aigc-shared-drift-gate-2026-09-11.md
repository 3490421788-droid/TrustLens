# INT-M2 AIGC 双路共同漂移与 JPEG 质量门禁

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 输入：同一变体 Manifest 下 AIDE 与 CO-SPY 各 300 条逐图观察。
- 对齐：variant ID、操作名和输出图片 SHA-256 全部一致。
- 诊断：以绝对 raw score 漂移 0.5 为非校准观察阈值，105/300（35%）变体两路同时高漂移。
- 安全改动：JPEG 字节输入的 AIDE/CO-SPY Evidence 改为 `input_quality=degraded`、`evidence_strength=low`，附可见限制；不修改 raw/risk score 或 relation。报告聚合升级为 `int_m2_quality_gated_rules_v2`，降级的 AIGC 原始分保留在图像维度审计，但不再抬高总体风险。

## 共同漂移

| 变换 | 两路同时高漂移 | 任一路高漂移 |
|---|---:|---:|
| JPEG 60 | 28/30（93.3%） | 30/30（100%） |
| JPEG 80 | 28/30（93.3%） | 30/30（100%） |
| JPEG 95 | 25/30（83.3%） | 29/30（96.7%） |
| 模拟截图 | 23/30（76.7%） | 29/30（96.7%） |
| resize 0.50 | 1/30（3.3%） | 28/30（93.3%） |
| 其余五类 | 0/150 | 各类 0—4/30 |

全体 AIDE/CO-SPY 绝对漂移 Pearson 相关系数为 0.572564，但逐变换相关并不稳定。0.5 只是定位共同敏感样本的诊断阈值，不是风险决策阈值；没有真值时，共同漂移也不能称为共同分类错误。

比较报告 SHA-256：`b35c294d02484eb7e4e4719e40ff71ad4b20e0cf8fc295efb248eba89b3dd9bc`。它锁定的上游 AIDE/CO-SPY 报告 SHA 分别为 `110db7ab...` 与 `b61d9d75...`，机器产物位于 Git 忽略的 `artifacts/aigc_variant_comparison_300_2026-09-11.json`。

## 质量门禁设计

`assess_aigc_input_quality()` 只读取原始字节魔数，不信任文件扩展名。检测到 JPEG SOI 时：

- Evidence 仍保留模型原始 logit、softmax/sigmoid 和风险排序分；
- `input_quality` 从 acceptable 降为 degraded；
- `evidence_strength` 从 medium 降为 low；
- limitations 明示本机矩阵中的共同重编码敏感性，并说明降级不代表图片真伪。

非 JPEG 输入保持现有口径。当前不尝试识别“PNG 包装的截图”，也不凭压缩格式直接改变 relation，这避免在没有批准标签时过度推断。

## 报告聚合闭环

检查发现原先的 `int_m2_rag_xmodal_rules_v1` 虽会把总体输入质量标为 degraded，却仍将 degraded AIGC 的支持关系分数纳入总体风险最大值，形成显示与聚合不一致。v2 采用以下边界：

- 图像取证维度仍显示所有模型的最高原始风险分，便于追溯；
- 只有 `relation=supports` 且 `input_quality=acceptable` 的非人脸 AIGC Evidence 才能抬高总体风险；
- 发现降级 AIGC Evidence 时，在 `missing_information` 增加“原始或无损图片”，并生成重跑建议和显式限制；
- 不改变 MediaPipe、评论取证、宣称核验和跨模态链的现有聚合边界。

针对该规则新增报告级回归测试，连同全仓测试结果为 `532 passed`。这仍不是准确率验证：v2 只保证证据质量与聚合行为一致。

## 后续验证

1. 在获批真实/合成混合 GroundTruth 上按 JPEG quality 和截图链分别校准。
2. 增加 WebP、平台二次转码和聊天应用截图，但保持来源与许可记录。
3. 由另一成员复核质量提示、UI 展示和原始分数不变性后再关闭 B-ROBUST-01。
