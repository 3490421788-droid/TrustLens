# 成员 A 本地 RAG 模型环境记录

> 日期：2026-08-09（Asia/Shanghai）
> 用途：`A-RAG-01` 本地真实模型链与离线保底

## 硬件与运行时

```text
GPU：NVIDIA GeForce RTX 4060 Laptop GPU
显存：8 GB
Python：3.11.15
Torch：2.11.0+cu128
Transformers：5.14.1
Sentence Transformers：5.6.1
bitsandbytes：0.50.0
```

模型位于仓库外的 `/path/to/trustlens/model_cache`，不进入 Git、Git LFS、PR 或交付包。三套模型均为公开开源权重，不需要 API Key；官方 repository、revision、许可、大小和 SHA-256 见 `models/member-a-rag-models.lock.json`。

## 复现命令

下载或校验冻结模型：

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\download_rag_models.py `
  --model-root /path/to/trustlens/model_cache

/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\download_rag_models.py `
  --model-root /path/to/trustlens/model_cache `
  --verify-only
```

真实运行：

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\run_claim_rag.py `
  --text '连续使用7天，产品具有美白功效' `
  --model-root /path/to/trustlens/model_cache `
  --output artifacts\rag_model_run.json
```

真实模式只要任一 Claim 使用 fallback，脚本就返回退出码 `2`。运行记录保存在 ignored `artifacts/`，仓库仅保存摘要和记录哈希。

## 实测

- BGE-M3 CUDA 嵌入：相似中文宣称余弦相似度 `0.8771367`；
- reranker：相关证据 `0.7953630`，无关证据 `0.0053821`；
- 123-Chunk BGE → reranker → Qwen 完整运行：`fallback_count=0`；
- 两条产品宣称均正确区分为“只有监管背景、缺少产品特定证据”；
- 总耗时 `79.305s`，峰值显存 `4785.529MiB`；
- Qwen 使用可选快速路径缺失时的 Torch fallback；该 fallback 是算子实现路径，不是 TrustLens 业务 `fallback_used`。

## 首轮审查后完整快照复核

- 将 BGE-M3、reranker 和 Qwen 的配置、tokenizer、索引及权重全部纳入大小和 SHA-256 清单；
- 下载器和三个运行后端在加载前共用完整允许文件集校验；
- 本机 `/path/to/trustlens/model_cache` 三套冻结目录逐项复核通过；
- 修复后真实链复跑：`83.283s`，峰值显存 `4785.529MiB`，`fallback_count=0`；
- 两条结果均为 `not_found + regulatory_context + 零引用`；运行记录 SHA-256 为 `1f99cacb0b2dcf1a5711f44374de5f2c00c4f8add58aee474bf5695846edd553`。

## 边界

- 这是本地 `local_fallback` 实测，不替代未来服务器 `server_standard` 的 Qwen3.5-9B、P95 和 20 次稳定性门禁；
- 当前知识库是监管资料库，不包含具体产品功效试验摘要，因此不能据监管规则输出产品功效已获证实；
- `not_found` 表示当前知识库证据不足，不等于宣称为假；
- 未创建 PR，未合并 `main`。

## 跨机复验状态

- B 已在提交 `3b6a34877829ce108b9397ce6b37bb141fbe2829` 关闭三个 P1；
- BGE-M3 与 reranker 的完整冻结文件映射已由 B 独立校验；
- B 本机暂缺同一冻结 Qwen3.5-4B 权重，真实 Qwen 推理和规范化业务结果指纹对照尚未完成；
- 后续取得同一 Qwen 快照后补做该门禁，完成前 `A-RAG-01` 保持 `REVIEW`。

## 跨机结果指纹冻结

- A 连续两次真实运行的业务结果指纹均为 `68d233a847858d07108fba97c4c0d9a96ebd8f7e8e30ca0f9b491ca3017a20a8`；
- 两次完整运行 JSON 分别记录时间和性能，因此文件 SHA-256 不同，不作为跨机相等条件；
- B 应使用 `--expected-result-fingerprint` 自校验业务结果，一致时 CLI 返回 `0`，不一致时返回 `3`；
- 详细下载、完整模型校验和运行命令见 `docs/handoffs/a-rag-01-qwen-cross-machine-2026-08-09.md`。

## 跨机门禁最终结果

- B 复验提交：`69b432fbf829c2558040b76dfd5e28801099e481`；
- 三套模型共 `28` 个冻结文件、`13,931,471,037` 字节，下载后校验和独立 `verify-only` 均通过；
- B 正式运行 `70.906s`，峰值显存 `4785.529MiB`，CLI 退出码 `0`；
- `fallback_count=0`，`matches_expected=true`，业务指纹与 A 完全一致；
- B 完整运行 JSON SHA-256：`bde4fd437601e8ddb0d32c59c3deffd7a238348b62cde0363439dd7acd0cb407`；
- 跨机门禁关闭，`A-RAG-01` 更新为 `DONE`。
