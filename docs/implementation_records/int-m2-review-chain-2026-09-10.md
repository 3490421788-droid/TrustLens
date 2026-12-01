# INT-M2 联合版本第一阶段：评论证据链接入

## 结论

- 日期：2026-09-10（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 起点：`b/B-REVIEW-A-UPLOAD-01@3c21418`
- 评论实现来源：`b/B-REVIEW-01@37c679c`
- 当前状态：进行中；本阶段只关闭评论链的代码接入，不代表完整联合 Demo 已关闭。

现有上传、OCR、MediaPipe、RAG 和跨模态代码基线保留。评论取证 v3 已迁入应用工作树，并在 `local_fallback` 中按输入条件加入同一 Run：案例有评论时执行 BGE-M3 + HDBSCAN，生成 `review_forensics` Evidence、原始 JSON 和 UTC+8 时间图；没有评论时不启动评论模型，报告明确标记该维度不可用并登记缺失输入。

## 基线表

| 能力 | 冻结来源 | 本阶段状态 |
|---|---|---|
| API/UI/OCR/FACE/真实运行骨架 | `integration/INT-M1-REAL-EVIDENCE@5a37a1d`，经当前上传分支继承 | 保留 |
| RAG | `a/A-KB-RAG-01@ebd50e5` | 代码保留，尚未接入 INT-M2 统一调度 |
| 跨模态 | `a/A-XMODAL-01@2cdb77d` | 代码保留，尚未接入 INT-M2 统一调度 |
| 安全上传 | `a/A-UPLOAD-01@19b60ef`，B 复验 `3c21418` | 保留 |
| 评论取证 | `b/B-REVIEW-01@37c679c` | 本阶段已接入统一 Run/Report |
| AIGC | `b/B-AIGC-01@38bbb0a`，A 复验 `abbbea0` | 待迁入并接入统一调度 |
| 局部篡改 | `b/B-VISION-01@1010f26` | 待独立收口后迁入 |

## 风险融合边界

评论 `risk_score` 是未校准排序信号，不是评论造假概率。真实模型冒烟中，两条自然评论可因语义接近形成单簇并得到较高原始排序分，但 v3 没有定位到规范化重复文字，`relation.status=insufficient`。因此 INT-M2 规则只在评论 Evidence 明确为 `supports` 时允许它抬高整案风险；证据不足的评论分仍在评论维度展示，但不进入整案最大风险。该规则有独立回归测试，防止 UI 把主题相似误写成虚假评论结论。

## 验证

- Python 全量测试：422 passed。全仓 Ruff 仍只有基线已记录的 3 项告警（打包脚本 TRY004 两项、OpenAPI 导出脚本 I001 一项），本阶段新增/修改文件定向 Ruff 通过。
- 新增 INT-M2 融合测试：3 passed，覆盖第三模块进入 Run、无评论降级、未校准高分不抬高整案风险。
- 前端：3 个测试文件、9 项测试通过；lint、TypeScript、Vite build 通过。
- 真实 BGE-M3 + HDBSCAN CPU 冒烟：`case_smoke_001` 两条评论完成；模型 revision `5617a9f61b028005a4858fdac845db406aefb181`；生成两个 Artifact 并完成 SHA-256 校验：
  - `raw_output.json`: `79b5e42c9d04ba613c542851bdb3e9f9d15aad4f5d9660a616a682ae6fe0896f`
  - `timeline.svg`: `a70434bb4c073f432cc2128d8536e5a4a597a3a23dea4d4d1d297978925fde38`

真实冒烟只证明模型、合同和 Artifact 链能运行，不证明检测准确率。控制台中文显示受当前终端编码影响，落盘 JSON 使用 UTF-8；后续前端实际展示验收仍需检查原文、高亮 ID 和重复原因。

## 尚未关闭

1. 尚未在一次实际 HTTP 请求中同时运行 OCR、FACE 和评论三个真实模型；本机模型环境需要按 README 注入后再做联合运行。
2. RAG、跨模态、AIGC 和 IML-ViT 尚未进入同一调度器；不能把本阶段称为完整五链或六链 Demo。
3. 评论长输入预算、真实独立正常对照和非重复行为异常仍未关闭。
4. 尚未推送、合并主分支或建立远程 PR。
