# INT-M2 AIGC 转码与聊天截图鲁棒性预览

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 状态：`B-VAR-IMG=DOING`、`B-ROBUST-01=DOING`；全部数据 `formal_admission=false`。
- 在原 300 张预览基础上新增 WebP Q80、平台双 JPEG 转码和无品牌聊天界面 PNG 包装各 30 张，形成 390 张/13 配方 v3 预览。
- AIDE 与 CO-SPY 均完成 390/390、零失败。WebP 和双 JPEG 是两路共同高漂移域；聊天 PNG 主要影响 AIDE，不能仅凭 PNG 容器统一降级。
- 质量门禁据此扩展到 JPEG 与魔数确认的有损 WebP；不把普通 PNG 或 WebP lossless 误判为有损截图。

## v3 预览合同

- 源：15 组、30 张全合成父图；旧 300 张与 v2 的输出 SHA-256 逐项一致，新增 90 张。
- 目录：`artifacts/image_variant_preview_390_2026-09-11_v3/`（Git 忽略）。
- 文件：390 张图 + Manifest + Summary，共 392 个文件、409246536 bytes。
- 容器分布：JPEG 150、PNG 210、WEBP 30。
- 每条 v2 记录新增 `container_format`；校验器使用实际解码格式复核该字段，不信任文件扩展名。
- 独立校验：390/390 解码与哈希通过，错误 0。
- Manifest SHA-256：`5d0446771319849883c4630cc7b8eb734c4f9890fd06fe224c0bdc5cd7c12ef0`。
- Summary SHA-256：`0cf62c122ba375f50dc49a0d478331f8306fb9193c0320a57fbe0f46a936b93e`。

## 新增三类的未校准漂移

绝对漂移均相对各自父图 raw score；0.5 仅为内部诊断阈值，不是分类阈值。

| 操作 | AIDE 平均 / P95 | CO-SPY 平均 / P95 | 双路高漂移 |
|---|---:|---:|---:|
| WebP Q80 | 0.684866 / 0.837480 | 0.924698 / 1.000000 | 26/30 |
| 平台双 JPEG | 0.748056 / 0.850417 | 0.948148 / 1.000000 | 26/30 |
| 聊天截图 PNG | 0.467425 / 0.678642 | 0.017435 / 0.068295 | 0/30 |

完整 390 图矩阵：

- AIDE：390/390、P50/P95 502.677350/532.523110 ms、峰值 CUDA 分配 3632.684 MiB；报告 SHA-256 `3465cea7233f06d48a5941c23370e1dea5a878a8653029d2e8b241bb1c1506f8`。
- CO-SPY：390/390、P50/P95 66.036200/80.923240 ms、峰值 CUDA 分配 1667.625 MiB；报告 SHA-256 `4aaefd4bc6d16b11ae0fc1f3678e6f75a163c6d6a2853eab8110ebfd682cfefc`。
- 双路对齐：157/390 在两路都超过 0.5，整体漂移 Pearson 0.580090；报告 SHA-256 `21c1b0e4c25d088dcced295385f4f1243bfe5b6eea133802fb7de2a16d075f8c`。

## 决策边界

1. 有损 WebP 与 JPEG 一样，将 AIDE/CO-SPY Evidence 标为 `input_quality=degraded`、`evidence_strength=low`；raw score 保留审计但不进入总体风险聚合。
2. WebP lossless 的 `VP8L` 魔数不自动降级；RIFF chunk 解析同时覆盖 `VP8X` 外壳中的有损 `VP8 `，并对截断/越界 chunk 保守返回未识别。没有证据支持把所有 WebP 容器视为有损。
3. 聊天 PNG 只在 AIDE 上出现明显漂移，CO-SPY 基本稳定，而且运行时无法仅靠 PNG 魔数识别截图来源；本轮不增加 PNG 一刀切规则。
4. 上述观察来自全合成预览、没有批准真值，不能称为准确率下降、误报率或真实域泛化结论。

## 验证

- AIDE 与 CO-SPY Adapter 均新增 JPEG/有损 WebP 参数化 Evidence 降级回归；WebP 路径不只停留在独立质量函数测试。
- 对 v3 实际图片字节逐项复核：30/30 WebP Q80 与 30/30 双 JPEG 均得到 `degraded`，30/30 聊天 PNG 保持 `acceptable`；判定基于容器魔数而非扩展名。
- Python 全仓 553 项通过；全仓 Ruff 与相关文件 mypy 通过。
