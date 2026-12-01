# A → B：A-RAG-01 三个 P1 定向复验请求

> A 分支：`a/A-KB-RAG-01`
> 范围：BGE-M3 召回、reranker 重排、Qwen3.5-4B 复核与模型降级
> 状态：REVIEW

> B 首轮审查提交：`97d4c31cf4ff43404ee6c8fa48f31b0a1efd4bbd`

请 B 基于本报告所在的 A 精确提交独立复验，不把 B 分支合入 A，不创建 PR，不合并 `main`。

## 本轮 P1 修复

1. `supported/contradicted` 的产品级证据资格改由冻结 `KBSource.source_type` 确定性判定；所有引用均为 `brand_first_party` 才允许形成结论，当前纯监管 KB 的结构合法错误输出会以 `QWEN_EVIDENCE_SCOPE_MISMATCH` 降级；
2. Pipeline 捕获模型延迟导入失败；CLI 对 torch 缺失和 CUDA 不可用也会先写安全运行记录，再返回退出码 `2`；
3. 三个模型的配置、tokenizer、索引和权重全部登记大小及 SHA-256；下载器和三个运行后端共用完整快照验证，并拒绝缺失、篡改和额外载荷。

## 请重点复验

1. 在当前纯监管 KB 上分别伪造 `supported` 和 `contradicted + product_specific`，确认均降级为 `not_found + regulatory_context + 零引用`；
2. 构造冻结 `brand_first_party` 来源，确认只有所有已选引用均具备该类型时才允许产品级判定；
3. 分别模拟 torch、sentence-transformers、transformers、bitsandbytes 缺失和 CUDA 不可用，确认记录存在、错误码稳定且退出码为 `2`；
4. 篡改或删除 config/tokenizer/index，或在模型目录注入额外载荷，确认下载器 `--verify-only` 与对应运行后端均在加载前拒绝；
5. 复核原有 123-Chunk、前 20 → 前 5、候选 ID 和 `not_found` 语义门禁没有回归。

## A 侧结果

```text
真实运行：2 claims / fallback_count=0 / 83.283s / 4785.529MiB
真实结果：两条均 not_found / regulatory_context / 0 citations
P1 定向专项：21 passed
Python 正式全仓：329 passed
本轮文件 Ruff check/format：PASS
三套真实模型完整快照：PASS
```

修复后真实运行的 ignored JSON artifact SHA-256 为：

```text
1f99cacb0b2dcf1a5711f44374de5f2c00c4f8add58aee474bf5695846edd553
```

请给出 `PASS`、`PASS_WITH_NOTES` 或 `CHANGES_REQUESTED`，并区分阻塞问题与服务器标准档等后续范围。

## B 定向复验结论

- B 复验提交：`3b6a34877829ce108b9397ce6b37bb141fbe2829`；
- 结论：`PASS`，三个 P1 全部关闭；
- B 专项 `28 passed`，Python 全仓 `329 passed`，Ruff check/format 通过；
- B 已独立验证监管来源不能升级、依赖/CUDA 会安全降级、辅助文件篡改或注入会拒绝。

`A-RAG-01` 暂不更新为 `DONE`。保留 `REVIEW` 的唯一原因是 B 本机暂无同一冻结 Qwen3.5-4B 权重，因此真实 Qwen 推理尚未完成跨机独立复现。跨机门禁已改为三模型文件哈希、真实推理和规范化业务结果指纹对照；完整运行 JSON 含机器相关元数据，各自留档而不要求哈希相同。具体命令见 `docs/handoffs/a-rag-01-qwen-cross-machine-2026-08-09.md`，不重新审查已关闭的三个 P1。

后续 B 已在提交 `69b432fbf829c2558040b76dfd5e28801099e481` 完成上述跨机门禁并给出 `PASS`。三个 P1 与跨机真实模型复验均已关闭，`A-RAG-01` 更新为 `DONE`。
