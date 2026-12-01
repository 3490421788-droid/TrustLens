# A → B：A-RAG-01 Qwen 跨机真实复验

> A 分支：`a/A-KB-RAG-01`
> A 基线：本报告所在精确提交
> 状态：REVIEW，仅剩跨机真实模型门禁

## 验收口径

跨机复验分为三个独立部分：

1. 三套模型的冻结允许文件集、大小和 SHA-256 逐项一致；
2. 同一输入的 `result_fingerprint.sha256` 与 A 冻结值一致；
3. 两台电脑各自保存完整运行 JSON 并记录文件 SHA-256，但不要求完整 JSON 哈希相同。

完整运行 JSON 包含 `created_at`、设备、耗时和峰值显存，这些字段跨机必然不同。业务指纹只覆盖输入、Claim、状态、证据范围、引用身份、模型 revision 和降级字段，不覆盖运行时间、设备、性能、候选浮点分数或模型生成的说明文本。

A 冻结业务指纹：

```text
68d233a847858d07108fba97c4c0d9a96ebd8f7e8e30ca0f9b491ca3017a20a8
```

A 连续两次真实运行均得到该指纹，`fallback_count=0`，CLI 返回 `0`。两份完整 JSON 的文件哈希不同，证明业务指纹与机器相关运行元数据已正确分离。

## B 下载与校验

请使用干净模型根目录，不要直接使用包含 README、图片、ONNX 等额外文件的旧 Hugging Face 全量缓存。三套冻结载荷约 13.9 GB，不需要 API Key，权重不得提交 Git、Git LFS、PR 或交付包。

```powershell
$modelRoot = '/path/to/trustlens/model_cache/rag-cross-machine'

python scripts\download_rag_models.py `
  --model-root $modelRoot

python scripts\download_rag_models.py `
  --model-root $modelRoot `
  --verify-only
```

预期三个模型均输出 `verified=`，revision 分别为：

```text
BGE-M3：5617a9f61b028005a4858fdac845db406aefb181
reranker：953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e
Qwen3.5-4B：851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a
```

## B 真实运行

```powershell
python scripts\run_claim_rag.py `
  --text '连续使用7天，产品具有美白功效' `
  --kb-root data\kb `
  --model-root '/path/to/trustlens/model_cache/rag-cross-machine' `
  --output artifacts\rag_model_cross_machine_b.json `
  --expected-result-fingerprint '68d233a847858d07108fba97c4c0d9a96ebd8f7e8e30ca0f9b491ca3017a20a8'
```

通过条件：

- CLI 退出码 `0`；
- `fallback_count=0`；
- `result_fingerprint.matches_expected=true`；
- 两条 Claim 均为 `not_found + regulatory_context + 零引用`；
- B 记录本机设备、耗时、峰值显存和完整 JSON 文件 SHA-256；
- 模型目录与运行 artifact 均不进入 Git。

业务指纹不一致时 CLI 返回退出码 `3` 并输出 `RESULT_FINGERPRINT_MISMATCH`。这种情况应保留 B 的完整运行记录并比较规范化 payload，不得把失败结果改写为通过。

复验通过后，B 提交独立记录及完整提交 SHA；A 再将 `A-RAG-01` 从 `REVIEW` 更新为 `DONE`。本轮不创建 PR、不合并 `main`。

## B 最终复验结果

- B 复验提交：`69b432fbf829c2558040b76dfd5e28801099e481`；
- 结论：`PASS`；
- 三套模型 `28` 个冻结文件、`13,931,471,037` 字节，下载和独立 `verify-only` 均通过；
- CLI 退出码 `0`，`fallback_count=0`，`matches_expected=true`；
- 业务指纹与 A 完全一致，两条 Claim 均为 `not_found + regulatory_context + 零引用`；
- B 完整运行 JSON SHA-256：`bde4fd437601e8ddb0d32c59c3deffd7a238348b62cde0363439dd7acd0cb407`；
- Claim/RAG 专项 `32 passed`，Python 全仓 `333 passed`，Ruff check/format 通过；
- 模型和运行 JSON 未进入 Git/Git LFS，未创建 PR、未合并 `main`。

跨机门禁已经关闭，`A-RAG-01` 可更新为 `DONE`。
