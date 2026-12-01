# INT-M2 跨模态长尾分段剖析

## 结论

八模块 20 次真实 HTTP 结果中，cross_modal 的 P50/P95/max 为 89009.5/139956/228990 ms，是总链路主要长尾。新增两类只读剖析工具后确认：权重加载不是唯一主因，Qwen 图文生成及结构化输出重试占据更大时间；把 Qwen 输入统一缩到最长边 384 的收益不稳定，当前不进入生产默认。

## 冷启动分解

`scripts/profile_xmodal_cold_start.py` 对冻结模型分别做 3 次“快照校验 + 模型加载”，不运行推理：

| 模型 | 加载 P50 | 加载 P95 | PyTorch 峰值分配 |
|---|---:|---:|---:|
| SigLIP 2 | 5795.1052 ms | 12583.80466 ms | 2189.259 MiB |
| Qwen3.5-4B 4-bit | 10899.9819 ms | 12805.51068 ms | 3170.453 MiB |

报告 SHA-256：`f8a3c25a18c6a973674bedc1dd66f343f90ffcb1368f3b26c1b7b846555a9c49`。报告锁定 SigLIP 单分片与 Qwen 两个分片的文件名、字节数和 SHA-256；显存口径只是 PyTorch allocated，不是进程总显存。

## case001 三次分段

`scripts/profile_xmodal_phases.py` 使用完整 HTTP 快照中的同 Run 上游 Evidence，分别计时 SigLIP 加载、SigLIP 推理、Qwen 加载和 Qwen 生成。

| Qwen 输入 | SigLIP 加载 P50 | SigLIP 推理 P50 | Qwen 加载 P50 | Qwen 生成 P50 | 成功/失败 |
|---|---:|---:|---:|---:|---:|
| 原图约 1024×1536 | 6732.0879 ms | 201.9736 ms | 12871.837 ms | 46144.7357 ms | 3/0 |
| 等比最长边 384 | 6325.6093 ms | 152.0937 ms | 11866.9753 ms | 28309.5271 ms | 3/0 |

两组各自输出指纹均为 1、三次均一次生成成功。原图报告 SHA `3fbf6f87a88b1289d0cfb8ae1828c047e179e3473849340f963322b7236c6f4e`，384 报告 SHA `a60ea2093f6fd856112a5a8458cb6cc59318ae7ae51da450729f06b6b55da4c3`。在单个 Case 上，384 的 Qwen 生成 P50 下降约 38.7%，但这不足以上线。

## 跨案例反证

- `case_smoke_004`：原图 42362.4215 ms、一次生成成功、2 条 finding；384 为 74685.6428 ms，需要第二次纠错并产生 3 条 finding。缩放反而更慢且结构发生变化。
- `case_smoke_011`：完整 HTTP 曾在第二次纠错成功，cross_modal 为 143953 ms；之后的独立剖析中，原图和 384 都在两次生成后得到非法 JSON，分别耗时 114503.7791/77504.6906 ms。
- case011 失败报告 SHA：原图 `4c457602cd7f7e9f15b93a9b018d2d31a883a011c546d5b377046220d6f77622`，384 `62f78eb878104966b534fd955bcf25aba3615dc4fca175ce5b99f122fe773187`；错误均为 `QWEN_OUTPUT_NOT_JSON`。

剖析器现会在 Qwen 内部重试仍失败时记录 `failure_count`、`failure_codes` 和耗时并继续发布报告，不再只留下终端堆栈。

## 环境观察与决策

- 当前 Transformers 日志显示可选 fast path 依赖未安装，运行回退到 Torch 实现；未验证兼容性、数值一致性和显存前不安装。
- SigLIP 配置持续出现 BOS/EOS ID 警告；现有锁定模型仍能完成推理，未擅自修改上游配置。
- 不把 384 缩放接入正式 `QwenCrossModalReviewer`，也不据单案例估算整体提速。
- 下一安全方向是：先提高 JSON 约束成功率并为 prompt 建立版本锁，再单独评估模型常驻；任一行为变化都必须形成新配置指纹并重新跑性能门禁。

随后对一个显式 `concise_v2` 候选提示做了隔离实验：限制 JSON 为单行、最多 4 条 findings/limitations、每段不超过 80 个汉字，并强化第二轮括号/逗号检查。`case_smoke_011` 原图连续 3 次均在两轮生成后失败，成功 0、`QWEN_OUTPUT_NOT_JSON` 3，生成 P50/P95 145039.085/157770.29699 ms；报告 SHA `0a1f66fa26b2ceaf4dbae669ed98243e2c929687305f2f4ae0dd03d0fb0757dd`。该候选比 baseline 更差，实验代码已在提交前撤回，生产仍使用 `baseline_v1`。

因此下一步不能继续靠自然语言提示叠加来假设 JSON 会稳定，应优先评估模型/框架原生结构化约束或把生成结果限制在更小的机器可校验决策接口；引入前仍需冻结版本、故障注入与新配置性能门禁。

## fallback 可观测性修复

故障复核发现 `RealAnalysisRunner` 原先会把所有正常退出的模块硬编码为 `status=completed`、`fallback_used=false`。CrossModal Adapter 在 Qwen 两轮 JSON 均无效时会安全生成 Evidence，但降级事实只存在 `cross_modal_raw.json`，Run 合同会漏记。

现已在聚合前从 Evidence 指向的 `art_cross_modal_raw` 读取 `review.fallback_used`：路径必须留在 Artifact 根内，文件 SHA-256 必须与 Evidence 一致，字段必须为布尔值；否则整次真实分析按合同或数据完整性失败。真实降级时模块写为 `fallback_completed + fallback_used=true`，符合 Run schema，失败原因仍保留在 raw Artifact，不错误填入 completed 模块的 `failure_code`。

同类审计发现宣称 RAG 的 `art_claim_rag_summary` 已包含非负整数 `fallback_count`，也被旧聚合器遗漏。现复用同一哈希闭合 JSON 读取器，`fallback_count > 0` 时同样映射为 `fallback_completed`；布尔值、负数、缺失或非整数都拒绝。

新增回归覆盖跨模态/RAG 的哈希闭合 fallback 读取与 Run 模块映射。对既有 20 次 case001 压力快照逐个回溯两类 Artifact，40/40 哈希通过，实际跨模态 fallback 与 RAG fallback 均为 0，因此原压力数字无需更正，但现在后续运行可以可靠计数。

所有剖析输入都是现有全合成 smoke Case，结果不构成真实域效果评测。
