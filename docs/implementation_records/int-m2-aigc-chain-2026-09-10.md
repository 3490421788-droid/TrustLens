# INT-M2 联合版本第二阶段：AIGC 证据链接入

## 结论

- 日期：2026-09-10（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 本阶段输入：`b/B-AIGC-01@38bbb0a`，独立复核结论 `a/A-REVIEW-B-AIGC-01@abbbea0`
- 当前状态：CO-SPY 与 AIDE 已迁入并接入 INT-M2 调度；完整联合 Demo 仍未关闭。

## 实现边界

1. `local_fallback` 增加 CO-SPY 和 AIDE 显式开关，默认关闭，避免在缺少专用环境或权重时伪装成可用。
2. 启用时，统一 Runner 使用已有安全 CLI 调用隔离环境，并对 Python、源码目录、权重和 CLIP 本地目录做启动前门禁。
3. OCR、MediaPipe、CO-SPY、AIDE 和评论 Evidence 共用同一 `run_id`；每个模块保留独立运行状态、模型版本、Artifact 和哈希。
4. Report 的 `image_forensics` 维度现在保留全部图像 Evidence ID，不再用单值映射覆盖同维度证据。
5. 图像维度显示各模型排序分的最大值，但整案融合只接受 `relation.status=supports` 的信号；CO-SPY/AIDE 作为相关证据不累加，所有分数仍明确为未校准、非概率。

## 真实模型冒烟

在 `case_smoke_001` 的合成 after 图上，用本机 J 盘专用环境和锁定权重实际执行：

| 模块 | 未校准排序分 | relation | raw Artifact SHA-256 | Evidence JSON SHA-256 |
|---|---:|---|---|---|
| CO-SPY ProGAN fusion | 0.9973837733 | supports | `5decb47607de7591b211f0cfa4ba12d102e9ece936186611b77665932bd1e2ec` | `a0fcbb94772f62ab88c4527478975c77bad5a825ed3686d7d9fec5124f83e69b` |
| AIDE ProGAN classifier | 0.7632636428 | supports | `ae39b101406f3a2cf3555412e781e438de4533fec52beb1e26f98485dd439215` | `af172d3d33ccc861ad05a06e6c16459a3af36d1948da488fa6300a8eacbe5991` |

本次只证明当前 INT-M2 代码、隔离环境、权重、Evidence 合同和 Artifact 发布链可运行。输入是项目内部 AI 合成冒烟图，不是自然真实阴性，不能据此声称准确率、召回率或美妆域泛化能力。

## 验证

- AIGC/发布/回归专项：69 passed。
- INT-M2 API 和融合定向：16 passed（后续新增 AIGC 多 Evidence 覆盖）。
- Python 全量：459 passed。
- 本阶段修改文件 Ruff 与 `git diff --check`：通过。
- 前端未改动，沿用上一阶段已通过的 9 项测试、lint 和 build；下一阶段做实际多 Evidence 展示验收。

## 尚未关闭

1. 本机缺少已登记的 PP-OCRv6/MediaPipe 组合环境，因此本轮未伪造“OCR + FACE + CO-SPY + AIDE + review”一次 HTTP 全模型实跑。
2. AIGC 模型只有 ProGAN 训练域头，美妆域、未知生成器和自然真实对照仍需正式评测。
3. 前端需确认同一图像维度下的多条 Evidence、方法名、未校准标记和 Artifact 均可完整查看。
4. RAG、跨模态仍未进入统一调度；VISION 尚待独立收口。
