# A → B：A-KB-01 + A-RAG-01 联合审查请求

日期：2026-08-08<br>
分支：`integration/INT-M1-REAL-EVIDENCE`<br>
状态：等待 B 审查

请基于当前 A 分支精确提交审查以下范围，暂不创建 PR、不修改 A 分支、不合并 `main`：

1. `data/kb/source_catalog.jsonl`、`sources.jsonl`、`chunks.jsonl` 与 10 份本地快照的字节哈希一致性；
2. `KBSource.local_path` 的相对路径安全性和来源字段完整性；
3. 分块 `char_start/char_end` 是否能回查原始快照，`source_sha256` 是否贯穿引用；
4. Claim 抽取的原文字符跨度和五类规则标签；
5. Claim-Evidence 引用是否只能来自已冻结 Chunk，是否携带 URL、Chunk ID、字符跨度和 SHA-256；
6. `not_found` 是否保持为未知/证据不足语义，不能降级或升级成“虚假”；
7. 来源文件被修改或引用不存在 Chunk 时是否拒绝；
8. 当前实现只做离线规则召回，不能宣称已经完成 BGE、reranker 或 Qwen 模型调用。

专项测试：`tests/unit/kb` 与 `tests/unit/claims`，预期 `6 passed`。请返回审查结论、复现命令和精确提交 SHA；若发现问题，请在 B 审查分支记录，不直接改 A 分支。
