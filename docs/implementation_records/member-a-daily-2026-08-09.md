# 成员 A 2026-08-09 工作日志

> 当前分支：`a/A-XMODAL-01`
> 当前任务：`A-KB-01`、`A-RAG-01` 收口与 `A-XMODAL-01` 实施

## 今日完成

1. 读取独立资料检索任务，核对 6 个政府网页和 5 个本地监管文件；
2. 选择 6 个已核验政府页面与 4 个已核验附件组成正式 10 份候选，儿童化妆品规定保留为备用；
3. 下载 6 个政府页面和 3 个页面附件，将 4 个本地文件复制到本地 raw 目录；
4. 验证两个可直接重下的镜像附件与本地附件字节哈希一致；
5. 扩展 `KBSource`：页面/原件/标准化三层路径和哈希、来源等级、原发机构、许可和有效性备注；
6. 实现下载、Word/HTML 标准化、三层哈希校验和索引构建脚本；
7. 用 10 份真实全文替换全部占位摘要；
8. 将碎片化 3138 条分块优化为 123 条连续原文切片；
9. 修复专项测试使用非默认 chunk 大小时意外覆盖正式索引的问题；
10. 完成专项、全仓和 Ruff 门禁；
11. 固定《化妆品标签管理办法》NMPA 原发页面截图证据，登记路径、大小和 SHA-256；
12. 记录用户已逐份确认 10 份资料当前有效性，保留正式提交前再次复核规则和许可的门禁；
13. 实现私有 raw 证据包的确定性打包、自校验与篡改负向测试；
14. 生成 `trustlens-kb-raw-v1.zip`，17 个文件逐项通过，连续两次重建 SHA-256 一致。

## 验证

```text
10 个原始文件：通过
9 个来源页面：通过
1 个标签原发页独立截图证据：通过
10 个标准化快照重跑哈希：10/10 一致
冻结索引：10 sources / 123 chunks
专项：17 passed
Python 全仓：308 passed
Ruff check/format：PASS
私有 raw 包：17 files / deterministic PASS
ZIP SHA-256：b0b3390cb0434fe3607de33158fa776a54ee2adbe29846eb3402d655a3e852af
```

从仓库根目录直接收集测试时，既有 `scratch/pytest-*` 权限目录会触发收集错误；本轮保留这些历史目录不动，并限定正式 `tests/` 目录完成全仓验证。

## 阻塞与边界

- 标签管理办法脚本访问 NMPA 原发页仍返回 HTTP 412，已用人工浏览器截图补足独立页面证据；
- 10 份资料当前有效性已人工确认；正式比赛提交前仍必须再次核对后续修订、网站声明和赛事许可；
- `data/kb/raw/` 和生成的私有 ZIP 不进入 Git；B 已在第二台电脑完成私有包跨机复验；
- `A-KB-01` 已由 B 给出 `PASS_WITH_NOTES` 并满足关闭条件，更新为 `DONE`；
- `A-RAG-01` 的 BGE-M3、reranker、Qwen 和降级链已实现并进入 `REVIEW`；
- 未创建 PR，未合并 `main`。

## A-KB-01 收口

- B 审查分支：`b/B-REVIEW-A-KB-RAG-01`；
- B 审查提交：`59ced62e527afa6690cb937c45a18eb90f1a8b47`；
- 跨机结果：ZIP、Manifest、17/17 载荷、10/10 标准化、123 Chunk、两次确定性重打包全部通过；
- 已消除两个非阻塞备注：派生 JSONL 固定 LF；Word COM 在 raw 哈希预检后以强制禁用宏模式打开；
- 下一步进入原始 `A-RAG-01` 剩余范围：BGE-M3、reranker、Qwen 复核和模型降级测试。

## A-RAG-01 真实模型链

- 按官方冻结 revision 下载并校验 BGE-M3、bge-reranker-v2-m3 和 Qwen3.5-4B；三套权重均位于仓库外且不需要 API Key；
- 实现 123-Chunk BGE 召回、前 20 条 reranker 重排、前 5 条 Qwen 受约束复核；
- Claim 保留原命中词跨度，并新增所在分句上下文，修复“连续使用7天”只向模型传入“天”的问题；
- 增加产品特定证据与监管背景分层，仅监管规则不能形成具体产品功效的支持或反驳结论；
- 真实运行两条 Claim 均为 `not_found + regulatory_context + 零引用`，`fallback_count=0`；
- 实测总耗时 `79.305s`，峰值显存 `4785.529MiB`；
- 缺模型实测返回 `BGE_MODEL_MISSING`，两条安全降级，CLI 退出码 `2`；
- 新增模型锁、冻结下载/校验入口、正式运行入口和 B 独立审查交接；
- Claim/RAG 专项 `20 passed`，Python 正式全仓 `321 passed`，Ruff check/format 通过；
- `A-RAG-01` 更新为 `REVIEW`，等待 B 独立审查后才能决定是否 `DONE`。

## A-RAG-01 首轮审查整改

- 读取 B 审查提交 `97d4c31cf4ff43404ee6c8fa48f31b0a1efd4bbd`，确认 3 个 P1；
- 将产品级证据资格改为由冻结来源 `source_type` 确定性校验，监管来源不能被 Qwen 自行升级；
- 补齐缺 torch、sentence-transformers、transformers、bitsandbytes 与 CUDA 不可用时的结构化降级记录和退出码 `2`；
- 将三个模型的所有实际载荷文件纳入统一大小、SHA-256 和完整文件集门禁，后端与下载器共用同一验证器；
- 三套本机冻结模型完整快照复核通过；
- P1 定向专项 `21 passed`，Python 全仓 `329 passed`，本轮文件 Ruff check/format 通过；
- 真实链复跑 `2 claims / fallback_count=0 / 83.283s / 4785.529MiB`，两条仍为 `not_found + regulatory_context + 零引用`；
- `A-RAG-01` 继续保持 `REVIEW`，等待 B 定向复验，不提前更新为 `DONE`。

## A-RAG-01 三个 P1 复验结果

- B 基于 A 修复提交 `7751a314b2cd776ede04af4b3a937bfaa3cad427` 完成定向复验；
- B 报告提交：`b/B-REVIEW-A-KB-RAG-01@3b6a34877829ce108b9397ce6b37bb141fbe2829`；
- 结论：`PASS`，监管证据边界、依赖/CUDA 降级和完整模型快照三个 P1 全部关闭；
- B 专项 `28 passed`，Python 全仓 `329 passed`，Ruff check/format 通过；
- `A-RAG-01` 仍保持 `REVIEW`：B 本机暂无同一冻结 Qwen3.5-4B 权重，尚未独立复跑真实 Qwen 推理和 artifact 跨机哈希；
- 后续只补同一 Qwen 快照下的三模型文件哈希、真实推理及规范化业务结果指纹对照；完整运行 JSON 各自留档，不要求跨机哈希相同；不重开已关闭的三个 P1；
- 该跨机门禁通过后，再评估更新为 `DONE`。

## A-RAG-01 跨机结果指纹

- 新增确定性 `rag_result_fingerprint_1.0`，排除时间、设备、耗时、显存和候选浮点分数；
- CLI 支持预期指纹校验，业务结果不一致时返回退出码 `3`；
- A 连续两次真实运行均得到 `68d233a847858d07108fba97c4c0d9a96ebd8f7e8e30ca0f9b491ca3017a20a8`，两次 CLI 均返回 `0`；
- 两份完整运行 JSON 的 SHA-256 不同，符合机器相关元数据各自留档的设计；
- Claim/RAG 专项 `32 passed`，Python 全仓 `333 passed`，相关 Ruff check/format 通过；
- 新增 B 下载同一冻结权重并执行跨机复验的独立交接文档。

## A-RAG-01 最终收口

- B 在提交 `69b432fbf829c2558040b76dfd5e28801099e481` 完成跨机真实模型复验并给出 `PASS`；
- 三套模型 `28` 个冻结文件、`13,931,471,037` 字节全部重新下载并独立校验通过；
- B 正式 CLI 退出码 `0`，`fallback_count=0`，业务指纹与 A 完全一致；
- 两条 Claim 均保持 `not_found + regulatory_context + 零引用`；
- B 完整运行 JSON SHA-256：`bde4fd437601e8ddb0d32c59c3deffd7a238348b62cde0363439dd7acd0cb407`；
- B 专项 `32 passed`，Python 全仓 `333 passed`，Ruff check/format 通过；
- 三个 P1 与跨机真实模型门禁均已关闭，`A-RAG-01` 更新为 `DONE`；
- 下一项 A 任务为 `A-XMODAL-01`，应从本分支最终收口提交建立独立任务分支。

## A-XMODAL-01 实施

- 从 `a/A-KB-RAG-01@ebd50e5c9a58849a3e60f5196fbbcebdcdb13b01` 建立独立分支 `a/A-XMODAL-01`；
- 通读落地方案、赛事约束和 Evidence 1.1，冻结 SigLIP 粗筛、Qwen 受约束解释、双 Artifact 事务和 `unknown/insufficient` 语义；
- 下载并锁定 SigLIP 2 的 7 个载荷文件，确认官方 checkpoint 必须由 `AutoModel` 加载为 `SiglipModel`；
- 实现 SigLIP 图文/图图相似度、Qwen3.5 多模态结构化复核、Evidence 1.1 Adapter 和正式 CLI；
- 对非法 JSON、未知/重复引用、状态矛盾、Qwen 降级、输入哈希、预存目录和发布后回滚增加专项测试；
- `case_smoke_011` 真实全链运行通过：Qwen 首次输出合法 `unknown`，`fallback_used=false`，最终 Evidence 为 `insufficient` 且 `risk_score=0.0`；
- 双 Artifact 声明 SHA-256 与落盘文件 2/2 一致，模型权重和运行 JSON 均保持 Git ignored；
- XMODAL 专项 `13 passed`，Python 正式全仓 `346 passed`，本轮 Ruff check/format 和 `git diff --check` 通过；
- `A-XMODAL-01` 更新为 `REVIEW`，等待 B 独立审查，不提前标记 `DONE`；未创建 PR，未合并 `main`。
