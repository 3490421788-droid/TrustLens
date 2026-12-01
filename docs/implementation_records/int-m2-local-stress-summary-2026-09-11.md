# INT-M2 本地 Run 压力基线汇总

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 状态：本机 B-STRESS-01 验收物齐备，推进到 `REVIEW`；等待独立复核。
- 边界：本报告提供冻结单模型的本机压力结果，不代表完整 Agent 端到端或服务器标准档性能。

## 实现

`scripts/summarize_run_performance.py` 接收一个或多个已保存快照，先用正式 `Run` 合同验证，再按以下完整配置指纹分组：

1. `runtime_profile`；
2. 模块名称与顺序；
3. 每个模块的完整 `model_profile`。

每组分别输出 Run 与模块级耗时 min/P50/P95/max、状态计数、失败率和回退率。少于 20 个可比 Run 或存在缺失总耗时时，`formal_performance_claim_allowed=false`。报告不会根据少量样本外推性能，也不会把不同 OCR 锁或不同模块链路混算。

## 当前实跑汇总

输入为 2026-09-11 保存的三份 `local_fallback` 真实 HTTP Run：

| 配置 | 模块数 | 可比 Run | 单次总耗时 | 失败率 | 回退率 | 门禁 |
|---|---:|---:|---:|---:|---:|---|
| `49fcf900a107…` | 8 | 1 | 340702 ms | 0 | 0 | insufficient_runs |
| `794b1d6ae753…` | 7 | 1 | 154769 ms | 0 | 0 | insufficient_runs |
| `a8da356a87e7…` | 8 | 1 | 257716 ms | 0 | 0 | insufficient_runs |

三份快照分属三个配置：七模块链路缺少跨模态；两份八模块链路的 PP-OCRv6 模型锁身份不同。因此不能合并计算一个三样本 P95。生成的机器报告位于 Git 忽略的 `artifacts/int_m2_local_run_performance_2026-09-11.json`。

## 不在本机验收闭环内的后续项

- 完整八模块同一冻结配置连续至少 20 次运行；
- 峰值 CPU 内存及其他模型链的压力矩阵；
- 更多分辨率、压缩方式和输入质量的多图压力矩阵；
- `server_standard` 冷启动、OOM、结构化输出成功率及 P95 门禁。

这些项目属于后续端到端与服务器门禁；当前 B-STRESS-01 在独立复核前不得改为 DONE，也不得把单模型结果包装为完整 Agent 性能。

## 1000 评论单次真实压力

使用 `scripts/build_review_stress_case.py` 从现有团队全合成 Case 构建自包含压力输入：1000 个唯一 Comment ID、完整 UTC+8 时间、评分和不可逆账号哈希；其中 200 条来自 10 个重复模板，其余 800 条带唯一体验编号。该分布只用于吞吐、显存、合同与定位压力，不作为评论真实性效果集。

随后通过正式 `ReviewForensicsAdapter` 调用冻结 BGE-M3 + HDBSCAN，并用新增的可选 metrics sidecar 记录结果：

| 项目 | 结果 |
|---|---|
| 环境 | Python 3.11.15；NVIDIA GeForce RTX 4060 Laptop GPU |
| 评论数 | 1000 |
| 单次墙钟耗时 | 21324.367 ms |
| CUDA 峰值分配显存 | 2206.845 MiB |
| 执行 | succeeded=true；failure_type=null |
| 输出 | 20 个语义主题簇；200 条重复文字待核查定位；1000 个 SourceRef |
| Artifact | raw JSON 与 timeline SVG 均存在且 SHA-256 闭合 |
| 分数边界 | raw/risk=0.1411；calibrated=null，不是虚假概率 |

墙钟时间覆盖模型延迟加载、1000 条编码、HDBSCAN、Evidence 和 Artifact 生成；峰值为本进程 PyTorch `max_memory_allocated`，不是整卡占用。机器报告与压力输入均位于 Git 忽略的 `artifacts/review_stress_1000/`，不把合成评论正文提交到 Git。

- Case SHA-256：`d76d52b6709d34e49fad620d2332e6888a37ab29eb207ed6d43579c4c3a150d2`
- Metrics SHA-256：`e996180cccb1308a8f6f6d7c90cf8c8b174bacc2a77a03782a6ac06dc6cc1725`
- Evidence SHA-256：`44340d59a562089bed97abee9a972dea1333b6a6faaeb851b5d524d5ef85c31d`

单次正式 Adapter 墙钟结果之外，新增 `run_b_model_stability.py review` 子命令，在同一已加载模型上完成连续测量：

| 项目 | 结果 |
|---|---:|
| 预热 | 2 次 |
| 正式完成/请求 | 20/20 |
| 失败 | 0 |
| min / P50 / P95 / max | 2351.5256 / 2442.1640 / 2504.6432 / 2525.4250 ms |
| CUDA 峰值分配显存 | 2206.845 MiB |
| 输出指纹数 | 1 |
| acceptance | passed |

连续报告 SHA-256：`c07c55552f9c8f2039806714dd3a3d858dad8b63f8378309f5b9bf6668e5b881`。该耗时覆盖每次规范化、1000 条 BGE 编码、HDBSCAN 与行为统计；不包含由预热承担的首次模型加载，也不生成或覆盖正式 Evidence。

## Before/After AIDE 20 次稳定性

对 `case_smoke_001` 的团队全合成 before/after 两张图，使用同一冻结 AIDE 源码与 checkpoint 分别完成 2 次预热和 20 次正式推理。这里测量的是模型已加载后的单模型 CUDA 前向，不包含进程启动和 3.59 GB checkpoint 加载，也不等同于端到端 Agent 时延。

| 图像 | 完成/请求 | 失败 | P50 | P95 | 峰值分配显存 | 输出指纹数 |
|---|---:|---:|---:|---:|---:|---:|
| before | 20/20 | 0 | 73.3901 ms | 75.1140 ms | 3632.059 MiB | 1 |
| after | 20/20 | 0 | 77.4857 ms | 84.3752 ms | 3632.059 MiB | 1 |

- 源码 commit：`6725b710d5c437ab2f59792908ce0377dfc907de`
- checkpoint SHA-256：`ce3a9d66c124e4c24846a6e513d4c66a7e34a16c46bd46a8041f809c2a4a756e`
- before 报告 SHA-256：`61180a5ebe5a6b74907340175f9ef12a805d4eb004187828861a40e1521428d9`
- after 报告 SHA-256：`4075729848b6425d790e7959e6e4bd8de423efd6bfae5512986e84c48f9a58c7`

两组均零失败且 20 次输出指纹一致，满足本机该冻结 AIDE 配置的前向稳定性记录。raw softmax 仍是模型原生分数，不是经过项目数据校准的造假概率；两张样例也不支持检测准确率结论。
