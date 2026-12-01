# INT-M2 八模块真实 HTTP 联合冒烟

- 日期：2026-09-11
- 分支：`integration/INT-M2-UNIFIED`
- Case：`case_smoke_001`（全合成联调样例）
- 结果：HTTP 创建 Case、触发分析、读取 Run/Evidence/Report 全部成功。

## 实际链路

`PP-OCRv6 → MediaPipe → IML-ViT → Claim RAG → CO-SPY → AIDE → Review Forensics → Cross Modal`

- Run：`run_2d366bd28a0a46658edb27521f28fc8c`
- 状态：`completed`
- 总时长：`340702 ms`
- Evidence：8 份
- Artifact：14 份，逐项重算 SHA-256，缺失 0、失配 0
- 跨模态：SigLIP 2 revision `e8e487298228002f3d8a82e0cd5c8ea9c567f57f`；Qwen revision `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`；读取 7 份同 Run 上游 Evidence；两次约束生成后给出 `unknown`，`fallback=false`。
- Report：`overall.verdict=insufficient`，融合版本 `int_m2_rag_xmodal_rules_v1`。

SigLIP 2 的 7 个锁定文件（4,582,795,867 bytes）已下载到 J 盘并通过仓库锁文件的 revision、大小和 SHA-256 校验。PP-OCRv6 medium det/rec 也下载到 J 盘 PaddleX 缓存并完成实际 CPU 推理。

该 Case 本身是 AI 全合成样例，因此 CO-SPY/AIDE 高响应符合测试用途；整案风险分 `0.9973837733268738` 仍是未校准内部排序信号，不是造假概率。RAG `not_found` 与跨模态 `unknown` 均正确保留为证据不足，没有被改写成真假结论。真实运行快照、数据库和 Artifact 位于 Git 忽略的 `artifacts/`，不提交权重或本机绝对路径。

新增 `scripts/run_real_http_smoke.py`，通过应用内 HTTP 路由运行真实档，并以独占发布事务保存 Run/Evidence/Report 快照；重复或覆盖运行不会留下半写输出。
