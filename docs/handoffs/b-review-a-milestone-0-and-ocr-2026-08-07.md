# B 补审 A 侧 M0 与 OCR 四项任务交接（2026-08-07）

## 1. 目的与结论规则

A 侧 `A-SCHEMA-01`、`A-API-01` 和 `A-OCR-01` 已完成实现、本机验证和远端分支发布，但尚缺成员 B 的正式独立审查结论，因此继续保持 `REVIEW`。`A-UI-01` 已通过用户实际页面验收并标记为 `DONE`，本轮只补做非阻塞技术复核；只有发现会破坏接口或集成的可复现严重问题时才重新打开。

本轮采用一次累计补审、四项分别判定。B 必须对每项分别给出：

```text
PASS
PASS_WITH_NOTES
CHANGES_REQUESTED
```

总体通过不能替代单项结论。`PASS` 或无阻塞问题的 `PASS_WITH_NOTES` 可以关闭对应任务；`CHANGES_REQUESTED` 必须包含文件、行号或复现命令、实际结果、预期结果和严重性。B 只提交审查报告，不直接修改 A 的任务分支；需要修复时由 A 在原任务分支处理，再请 B 复验修复提交。

## 2. 分支与 Git 边界

请 B 建立专门审查分支：

```text
b/B-REVIEW-A-M0-OCR
```

建议从已验证集成基线建立：

```text
integration/INT-M0@55bbe4f21e79e2abc9fd37c43fd97aa5f94989c8
```

审查分支只保存审查报告、复验日志摘要和必要的测试夹具，不承载 A 产品修复。审查时使用独立 worktree 或 detached checkout 查看指定提交，禁止把任一 A 任务分支直接合入 B 的产品分支。

硬边界：

- 不修改或合并 `main`；
- 不创建 Pull Request；
- 不向 `a/A-SCHEMA-01`、`a/A-API-01`、`a/A-UI-01` 或 `a/A-OCR-01` 推送；
- 不提交模型权重、模型缓存、运行数据库、临时目录或真实运行 Artifact；
- B 完成后将审查报告提交并推送至 `b/B-REVIEW-A-M0-OCR`，等待 A 拉取复核；
- 未得到 A 的复核结论前，不根据本报告建立新的集成分支，不合并 `main`。

建议先执行：

```powershell
git fetch origin
git branch --show-current
git status --short --branch
```

如当前 B 工作树有未提交内容，不切换或覆盖该工作树；另建 detached worktree 查看目标提交。

## 3. 四个不重叠的审查区间

Git 祖先关系已经由 A 核对：

```text
A-SCHEMA-01 实现 2087f5e
  -> A-API-01 7f9a722
  -> A-UI-01 59b49ec
  -> integration/INT-M0 55bbe4f
  -> A-OCR-01 85e4b2e
```

为避免重复审查继承代码，按以下区间查看：

| 顺序 | 任务 | 远端分支/提交 | 审查区间 | 当前状态 |
|---|---|---|---|---|
| 1 | `A-SCHEMA-01` | `origin/a/A-SCHEMA-01@03b4cd5` | 产品实现 `b87c99a..2087f5e`；对接文档 `2087f5e..03b4cd5` | `REVIEW` |
| 2 | `A-API-01` | `origin/a/A-API-01@7f9a722` | `2087f5e..7f9a722` | `REVIEW` |
| 3 | `A-UI-01` | `origin/a/A-UI-01@59b49ec` | `7f9a722..59b49ec` | `DONE`，补做非阻塞复核 |
| 4 | `A-OCR-01` | `origin/a/A-OCR-01@85e4b2e` | `55bbe4f..85e4b2e` | `REVIEW` |

可用以下只读命令确认范围：

```powershell
git diff --stat b87c99a..2087f5e
git diff --stat 2087f5e..03b4cd5
git diff --stat 2087f5e..7f9a722
git diff --stat 7f9a722..59b49ec
git diff --stat 55bbe4f..85e4b2e
```

Schema 分支在 `2087f5e` 后只新增对接通知；API 从 `2087f5e` 建立，所以 Schema 产品实现已经进入所有后续 A 分支。B 的 `B-FACE-01` 也已实际接入 Evidence 1.1；本次仍需把这种事实上的兼容性验证登记为正式单项结论。

## 4. 环境基线

两台 Windows 电脑均按项目环境文档验收，复验时以各自已登记路径激活项目环境，不硬编码另一台电脑的 Conda 绝对路径。

共同版本基线：

```text
Python 3.11.15
Node.js 24.18.0
pnpm 11.20.0
PaddlePaddle 3.3.0
PaddleOCR 3.7.0
```

依赖事实源：

- `requirements-a.txt`；
- `web/package.json`、`web/pnpm-lock.yaml`、`web/.nvmrc`；
- `docs/环境与依赖要求.md`；
- `docs/environment_records/member-a-windows-2026-08-04.md`；
- B 电脑自身的环境记录。

Windows OCR 运行约束：

- PP-OCRv6 CPU 后端必须 `enable_mkldnn=False`；
- 同一进程使用 Torch 与 Paddle 时先初始化 Torch，或将 Adapter 分进程；
- pytest 使用工作树内独立 `--basetemp`，并关闭 cache provider；
- 测试结束后只清理本轮明确命名的临时目录。

## 5. A-SCHEMA-01 审查

重点核对：

1. Case、Run、Report、DatasetManifest 1.0 和 Evidence 1.1 的版本边界；
2. `input_sha256`、`artifacts[]`、`source_refs` 和 `mask_artifact_id` 的结构与交叉引用；
3. 强类型 `transform_chain` 是否足以表达 MediaPipe、IML-ViT、CO-SPY 和 AIDE 的正式输出；
4. 路径安全、小写 64 位 SHA-256、引用目标存在性和成对 Evidence 完整性；
5. Dataset 校验与提交包在图片修改、哈希不一致或 Artifact 不一致时是否拒绝；
6. JSON Schema 导出是否确定且无未提交漂移；
7. B 现有 MediaPipe Evidence 1.1 是否仍能通过共享合同测试。

建议执行：

```powershell
python -m pytest -q tests/unit/schemas tests/test_validate_dataset.py tests/test_build_submission_package.py
python scripts/export_json_schemas.py --output-dir scratch/review-a-schema-export
git diff --no-index -- src/schemas/json_schema scratch/review-a-schema-export
Remove-Item -LiteralPath scratch/review-a-schema-export -Recurse -Force
```

`git diff --no-index` 返回 0 表示无差异，返回 1 表示导出合同发生漂移。只清理上述明确的本轮临时目录。

A 侧历史门禁记录为 `184 passed`；B 应记录本次实际命令和实际结果，不直接复制 A 的数字。

## 6. A-API-01 审查

重点核对：

1. `/health`、Case、Run 和 Report 路由是否与 OpenAPI 一致；
2. SQLite 使用 `sqlite+aiosqlite`，快照写入与读取是否保持 Pydantic 合同；
3. Run、Evidence 和 Report 写入发生冲突时是否完整回滚；
4. `CASE_ALREADY_EXISTS`、`CASE_NOT_FOUND`、`RUN_NOT_FOUND`、`REPORT_NOT_READY`、`ANALYSIS_CONFLICT` 和 `DATABASE_UNAVAILABLE` 是否稳定；
5. `local_fixture` 是否明确不读取图片像素、不调用真实模型、不声称真实检测；
6. OpenAPI 与前端生成类型是否不存在合同漂移。

建议执行：

```powershell
python -m pytest -q tests/api tests/test_script_entrypoints.py
python scripts/export_openapi.py --output scratch/review-a-openapi.json
git diff --no-index -- web/openapi.json scratch/review-a-openapi.json
Remove-Item -LiteralPath scratch/review-a-openapi.json -Force
```

`git diff --no-index` 返回 0 表示无差异，返回 1 表示 OpenAPI 合同发生漂移。A 侧历史全仓记录为 `202 passed`；B 记录本机实际结果。

## 7. A-UI-01 非阻塞复核

本项已经通过用户实际页面验收，默认不回退状态。B 只需核对：

1. 类型是否来自 FastAPI OpenAPI，而不是另写一套接口模型；
2. 四页能否连接 fixture API，轮询 Run 并显示 Report；
3. fixture 页面是否明确风险分数不是造假概率；
4. 错误、空数据、加载和终态是否不会阻塞主流程；
5. 锁文件安装、测试和生产构建是否通过。

建议执行：

```powershell
Set-Location web
pnpm install --frozen-lockfile
pnpm test
pnpm lint
pnpm build
```

A 侧历史结果为 3 个测试文件、9 个测试通过，lint 和 build 通过；B 记录本机实际结果。视觉偏好或非阻塞样式建议写入 `PASS_WITH_NOTES`，不据此推翻用户验收。

## 8. A-OCR-01 审查

重点核对：

1. 模型调用前是否按原始文件字节复核 `CaseImage.sha256`；
2. EXIF、非 RGB 转换、resize 和 RGB/BGR 转换是否按实际顺序进入 `transform_chain`；
3. 模型坐标是否正确回映到 `original_display_image_px`；
4. `ocr_overlay.png` 和 `ocr_raw_output.json` 是否以多 Artifact 目录事务发布并在发布后复核哈希；
5. 原始文字、置信度、人工校正值、有效文字和校正状态是否可追溯；
6. 低置信未校正时是否保持 degraded/low，且高置信文字禁止被人工静默覆盖；
7. OCR 是否保持 `risk_score=0`、`relation.status=insufficient`，没有把识别置信度冒充真实性；
8. 模型后端错误、非法坐标、数组长度不一致、重复发布和落盘后篡改是否稳定拒绝。

建议先执行不依赖真实模型权重的合同测试：

```powershell
python -m pytest -q tests/unit/adapters/test_ppocr.py tests/test_script_entrypoints.py
```

真实 PP-OCRv6 冒烟建议在 B 已登记的同版本本地环境运行，并明确模型目录来自本机配置。不得下载或提交未经许可冻结的权重。A 侧历史结果为 OCR 专项 `23 passed`、正式 `tests/` 全量 `268 passed`；B 记录本机实际结果。

## 9. 报告格式与提交要求

B 的报告建议写入：

```text
docs/handoffs/b-review-a-milestone-0-and-ocr-result-2026-08-07.md
```

每一项至少记录：

```text
task_id:
reviewed_branch:
reviewed_range:
reviewer:
reviewed_at:
environment:
commands:
actual_results:
findings:
verdict: PASS | PASS_WITH_NOTES | CHANGES_REQUESTED
residual_risks:
```

提交并推送要求：

- 只提交报告和必要的审查测试；
- 提交信息建议为 `review(a): audit schema api ui and ocr`；
- 推送到 `b/B-REVIEW-A-M0-OCR`；
- 不创建 PR，不合并 `main`；
- 向 A 提供完整提交号，A 拉取后独立核对报告及新增测试；
- A 明确接受前，`A-SCHEMA-01`、`A-API-01` 和 `A-OCR-01` 继续保持 `REVIEW`。

## 10. 与本轮补审并行但不混入的遗留任务

以下两项仍由 A 侧跟进，但不属于“B 补审 A 四项”的范围：

1. 原四项 B 侧复核任务中的第三项：A 等待 B 对 `B-DATA-00` 弱标注与提交包审阅问题的反馈或修复提交，随后继续独立复验；
2. 原四项 B 侧复核任务中的第四项：A 在第二台电脑完成 `GATE-LFS` 非指针检查、完整 Case 校验和跨机 SHA-256 对照。

三条工作线必须分别记录：

```text
A 复验 B-DATA-00
A 执行 GATE-LFS 跨机验证
B 补审 A-SCHEMA-01 / A-API-01 / A-UI-01 / A-OCR-01
```

任何一条完成都不能代替另外两条，也不能据此提前合并 `main`。
