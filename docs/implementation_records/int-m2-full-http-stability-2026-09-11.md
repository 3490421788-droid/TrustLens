# INT-M2 八模块真实 HTTP 20 次稳定性

## 结论

- 日期：2026-09-11（Asia/Shanghai）。
- 运行档：`local_fallback`，同一 Windows 笔记本、同一 `case_smoke_001`、同一环境文件、串行单请求。
- 配置：PP-OCRv6、MediaPipe、IML-ViT、宣称 RAG、CO-SPY、AIDE、评论取证、SigLIP 2 + Qwen3.5 跨模态，共 8 模块。
- 结果：20/20 `completed`，失败 0，fallback 0，20 个 Run ID 唯一，只形成 1 个完整模型配置指纹。
- Run 总时延：min 233034 ms、P50 247974 ms、P95 299381.7 ms、max 387137 ms。
- 20 份快照的合同、引用和 280 个 Artifact 引用全部通过完整性校验。

现有样本门槛已从 `insufficient_runs` 变为 `passed`，因此可以报告本机冻结配置的描述性 P50/P95。它不是服务器性能、并发吞吐、准确率或比赛最终体验结论。

## 模块时延

| 模块 | P50 (ms) | P95 (ms) | max (ms) | 失败 / fallback |
|---|---:|---:|---:|---:|
| cross_modal | 89009.5 | 139956 | 228990 | 0 / 0 |
| claim_verification_rag | 54590 | 55875.55 | 55981 | 0 / 0 |
| ppocr_v6 | 28940.5 | 29856.85 | 31336 | 0 / 0 |
| review_forensics | 22602 | 23604.15 | 24709 | 0 / 0 |
| aide | 22642.5 | 23232.7 | 23721 | 0 / 0 |
| co_spy | 14365 | 15113.15 | 15230 | 0 / 0 |
| iml_vit | 12160 | 12961 | 19041 | 0 / 0 |
| mediapipe_face | 3287.5 | 3616 | 3711 | 0 / 0 |

跨模态是主要长尾来源。第 5 次 Run 的总时延为 387137 ms，其中 cross_modal 为 228990 ms；该有效长尾未从统计中剔除。下一轮体验优化应优先考虑模型常驻、异步进度展示或分层触发，但在测量前不承诺具体加速比例。

## 可复核产物

机器产物位于 Git 忽略目录 `artifacts/http_stability_20_2026-09-11/`：

- `run_01.json` 至 `run_20.json`：逐次 HTTP 快照；
- `summary_20.json`：性能汇总，SHA-256 `209a02fdecf814fcc70f4cb1d1b7286596ca48af2a0a42b7efda48b07637f641`；
- `evaluation_readiness_20.json`：合同、引用、Artifact 与效果指标门禁报告，SHA-256 `b9090d7e7e2ada92f8df8635557a7185fba7ed3870a12c5df7847d63a52a9401`。

Run 合同不记录跨子进程的统一峰值显存，因此端到端显存仍标记为未采集；不能拼接各单模型峰值充当整链峰值。

## 效果边界

- 工程可靠性 `passed` 只证明 20 次合同、引用和附件闭合。
- 12 个 smoke Case 全为合成、单一 manipulated 类，且掩码为弱标注。
- 未提供双人批准的 `EvaluationGroundTruth`，所以分类准确率、Pixel-IoU/F1、宣称核验准确率、评论真实性准确率和真实域泛化全部保持 `blocked/null`。
- Report 风险分是未校准排序分，不是造假概率；20 次重复同一 Case 也不是效果样本扩量。

## 状态

`B-STRESS-01` 保持 REVIEW，等待另一成员复核统计口径与产物哈希。`B-SERVER-01` 仍需独立服务器环境，不由本机结果替代。
