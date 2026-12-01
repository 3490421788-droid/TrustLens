# INT-M2 宣称核验 RAG Evidence 统一调度接入

- 日期：2026-09-11
- 分支：`integration/INT-M2-UNIFIED`
- 状态：正式 Adapter、统一调度、Report 映射和本机真实三模型冒烟均通过。

## 本轮实现

1. 新增 `ClaimRagAdapter`，把规则提取、BGE-M3 召回、bge-reranker-v2-m3 重排和 Qwen3.5-4B 约束复核转成 schema 1.1 `claim_verification` Evidence。
2. 每次执行生成 `claim_rag_raw.json` 与 `claim_rag_summary.json`；原始产物保留逐 Claim 状态、理由、候选、引用、模型 revision、降级和失败码，Evidence 声明的 SHA-256 会在发布后重算。
3. 新增事务化 CLI。Evidence 快照和 Artifact 目录共同取得发布所有权；任一步失败会回滚本次目标，避免只有 JSON 或只有 Artifact 的半发布状态。
4. `local_fallback` 新增默认关闭的 RAG 开关和独立 Python、知识库、模型根配置。运行时必须同时具备冻结知识库以及 BGE、reranker、Qwen 三份模型目录。
5. 调度顺序为 OCR → FACE → RAG → 可选 AIGC/评论 → XMODAL。跨模态启用时会收到同一 Run 的 RAG Evidence 临时快照。
6. Report 的宣称维度只在 RAG 给出 `supports/contradicts` 时标记完成；`not_found` 或安全降级保持 `insufficient`。明确反驳的 Evidence 只进入 `conflicting_evidence_ids`，不会同时列入 supporting。
7. 融合版本更新为 `int_m2_rag_xmodal_rules_v1`。RAG 风险分保持 0，不把检索分数、模型结论或反驳比例伪装成真假概率，也不直接抬高整案风险。

## 验证

- Adapter 单元测试：4 passed，覆盖完整 Artifact、支持/反驳映射、无宣称安全结果和结果集错配拒绝。
- RAG/INT-M2/真实调度定向：25 passed。
- Python 全仓：468 passed。
- 本轮变更文件 Ruff check 与 format：通过。
- 全仓 Ruff 仍有本轮前即存在的非相关问题：`build_submission_package.py` 两个异常类型规则、`export_openapi.py` 导入排序，以及历史计划文档/旧文件格式差异；本轮未擅自改动。

## 本机真实模型冒烟

- Python：`/path/to/anaconda/envs/trustlens/python.exe`
- GPU：NVIDIA GeForce RTX 4060 Laptop GPU
- 模型根：`/path/to/trustlens/model_cache/rag-cross-machine`
- 冻结文件：BGE-M3 27 个、reranker 15 个、Qwen 23 个。
- 独立三模型链：2 条 Claim，`fallback_count=0`，63.660 秒，峰值显存 4755.876 MiB，业务结果指纹 `689e025df10be91dccb01dc2956f09e89be3a0a374942faf2343528da6d114e5`。
- 正式 Adapter：`case_smoke_001` 识别 1 条 Claim，结果为 `not_found`，`fallback_count=0`，关系保持 `insufficient`；两份 Artifact 哈希闭合。
- Evidence：`artifacts/evidence_rag_int_m2_real_2026-09-11.json`（被 `.gitignore` 排除，不进入提交）。

`not_found` 表示冻结知识库中没有足够产品特定证据，不等于宣称为假。上述冒烟证明本机模型、合同与发布链可运行，不代表准确率、召回率或美妆域泛化水平。

## 尚未关闭

完整 HTTP 联合运行还受到 PP-OCR、MediaPipe、跨模态等其他冻结环境路径缺失影响；本次没有把 RAG 单链冒烟冒充完整六链 Demo。下一步盘点 VISION 分支并收口图像定位能力，再恢复缺失运行环境执行一次端到端 HTTP 验收。
