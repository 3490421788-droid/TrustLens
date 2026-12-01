# A 独立复核：INT-M2 工程就绪度、真值门禁与演示边界

## 冻结范围

- 分支：`integration/INT-M2-UNIFIED`
- 基线：`4ba3144`
- 待审 HEAD：`22b9cf2`
- 提交范围：`4ba3144..22b9cf2`
- 状态：仅本地提交，尚未 push、未建 PR、未合并 main。

提交序列：

1. `3e2f8cb` — Evidence/Run/Report 工程就绪度与效果指标门禁。
2. `d4d87d8` — PP-OCRv6 11 文件快照锁与加载前核验。
3. `436663b` — 环境文件驱动的可复现实链启动器。
4. `c658431` — `EvaluationGroundTruth 1.0` 与 JSON Schema。
5. `076f411` — 仅按验证通过、独立审核的 test 标签解锁指标。
6. `08b9597` — 看板状态与已验证运行事实对齐。
7. `22b9cf2` — 方法页实际运行档与评测门禁展示。

## 复核入口

- 评测实现：`src/evaluation/readiness.py`
- 真值合同：`src/schemas/evaluation_ground_truth.py`
- 真值 Schema：`src/schemas/json_schema/evaluation_ground_truth.schema.json`
- 评测 CLI：`scripts/evaluate_evidence_runs.py`
- 真值验证 CLI：`scripts/validate_evaluation_ground_truth.py`
- OCR 锁：`models/member-a-ocr-models.lock.json`
- 实链 runner：`scripts/run_real_http_smoke.py`
- 环境模板：`configs/int_m2_full.example.env`
- 方法页：`web/src/pages/MethodPage.tsx`
- 实施记录：`docs/implementation_records/int-m2-evaluation-readiness-2026-09-11.md`、`int-m2-ocr-model-lock-2026-09-11.md`、`int-m2-reproducible-demo-2026-09-11.md`、`int-m2-method-readiness-ui-2026-09-11.md`。

## 已有复验事实

- 环境文件驱动真实 Run：`run_9917ef9cffcd4f9a9bcb83aee428a6ac`。
- 结果：257716 ms、8 个模块、8 条 Evidence、14 个 Artifact、`fallback_count=0`；合同、引用和 Artifact SHA-256 全部闭合。
- PP-OCRv6 锁身份：`04a074321e53291ffb4e6a8e43823dbfc8c8527331390a2b25e3ee3972643147`，真实 PaddleOCR 后端初始化通过。
- Python 全仓：`499 passed`；评测相关 Ruff/Mypy 通过。
- 前端：10 项测试、ESLint、TypeScript/Vite build 通过；1440×1100 和 390×844 Chromium 检查无溢出，控制台 0 错误/0 警告。

## 请重点验证

### 1. 工程与效果结论严格分离

- 缺少 `EvaluationGroundTruth` 时，工程完整性可以 `passed`，但案例分类、Pixel IoU、真实域泛化、宣称准确率、评论准确率必须全部 `blocked/null`。
- 任何未校准 `risk_score` 均不得称为造假概率。
- 12 条全合成单一正类 smoke 不得产生正式准确率、F1 或泛化声明。

### 2. 真值合同拒绝错误升级

- creator 与 reviewer 相同必须失败。
- weak polygon 声称 Pixel-IoU/F1 金标准必须失败。
- 像素金标准未批准、掩码哈希不匹配、Claim/Comment 缺少依据必须失败。
- 合法测试真值只能解锁其实际覆盖的内部指标，不能自动解锁真实域泛化。

### 3. OCR 模型身份

- 任一文件缺失、额外、大小或 SHA-256 不一致时，应在 Paddle 初始化前拒绝。
- Evidence 的 `model_revision` 应包含锁身份与 `files=11`，不得仅记录目录名或可变别名。

### 4. 实链与 UI

- `--env-file` 必须先做完整路径预检；同 ID 同内容可安全复用，不同内容必须拒绝。
- 方法页运行档必须来自 `/health`，不能固定显示 `local_fixture`。
- 页面必须同时展示当前可证明事项与未解锁指标，窄屏不得隐藏关键边界。

## 期望回复

请对以下四组分别给出 `PASS`、`PASS_WITH_NOTES` 或 `CHANGES_REQUESTED`：

1. Evidence/Report 工程就绪度与效果门禁。
2. `EvaluationGroundTruth` 合同与指标解锁规则。
3. PP-OCRv6 锁与可复现实链 runner。
4. 方法页运行档、数据与效果边界展示。

若发现问题，请给出文件、最小复现和严重级别。不要直接 push、合并 main 或改写正式数据标签。
