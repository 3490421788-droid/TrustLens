<!-- 参赛阶段根目录 README 归档。保留原日期与记录，调整相对链接并脱敏本地路径。 -->

# 妆鉴 TrustLens：天池赛题 532496 项目资料导航

本目录用于开发天池“信任守护师—创造者的 AI 卫士”参赛作品。项目目标是构建可交互、可运行的美妆内容联合取证 Agent，联合分析正文、配图、功效宣称、评论和账号行为，输出风险、置信度、证据与处理建议。

## 单图跨模态合流（2026-10-15）

最新前端单图入口已与显式9B候选调用链合流；单图Face标记不适用，跨模态按配置执行。默认4B路由、失败/回退保护和同步分析接口保持。原实现见[实现与项目记忆](../../docs/implementation_records/single-image-xmodal-integration-20261015.md)；2026-10-15 已完成一次新UI真实单图验收，录像、证据与有限连续演示启动命令见[演示运行记录](../../docs/demo/candidate-continuous-demo-20261015.md)。候选分析预算默认每进程1次，显式设置 `TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT=5` 可连续演示5次（范围1–10，失败也计数），每次仍只生成一次。

9B 微调候选统一使用 `scripts/run_candidate_api.py --settings <已生成的配置文件>` 启动：`settings.default.json` 是单次验收入口，`settings.demo5.json` 是连续5次演示入口，两份都明确选择9B候选。先按[部署配置](../../configs/deployment/README.md)在目标环境生成配置，再加 `--dry-run` 检查；dry-run不加载权重或启动服务。真实推理沿用已验收的PEFT环境和冻结资产。普通用户仍从网页上传，无需选择模型；通用API默认值继续保留本地保底，不能将直接启动通用API等同于启用9B。

## 当前恢复点（2026-10-11）

`main` 是当前唯一权威产品入口。旧集成、审核和实验分支通过[历史归档映射与恢复说明](../../docs/archive/main-unification-20261011/README.md)按完整 SHA 取回；本地工作树及未提交成果继续保留。新任务从最新 `origin/main` 创建短期分支，完成审核与 CI 后合回 `main`。

发布链接检查的历史 P2 已修复：本地存在但未被 Git 跟踪的目标将被拒绝，原 strict xfail 已成为正常回归测试；专项11项全部通过。见[P2闭环与边界](../../docs/reviews/final-local-review-20261011/p2-tracked-link-closure.md)。下列1272/1270及1 xfail计数是修复前终审快照；本次修复的最终全量与精确main CI以闭环交付回执为准。

本地终审整合已完成：数据公开访问边界修复、消费型界面与状态真实性修复、独立数据工具、Claim60最小依赖运行入口。Python全量1272 passed / 1 xfailed / 11 subtests；前端21项、lint/build与fixture启动通过。mypy全部67个源文件通过；Ruff在明确的单文件冻结例外下通过；正式真值、真实长训、服务器与异机演示不在本轮通过范围。见[终审与整合报告](../../docs/reviews/final-local-review-20261011/README.md)及[数据审计](../../docs/reviews/final-local-review-20261011/data-audit.md)。

GitHub CI 已实际运行：Windows CPU 1270通过、2 CUDA跳过、1 xfail、11子测试通过；Ubuntu前端21项测试、lint/build通过。[CI与仓库整理](../../docs/reviews/final-local-review-20261011/repository-ci-followup.md)记录了备份恢复、历史分支取舍、环境差异和最终提交回执规则；[当前看板](../../docs/项目执行看板.md)统一后续门槛。

代码默认活动清单仍为12个smoke Case；共享服务器包的106个Case与其分区用途另行读取，不把历史58行物化清单强行覆盖到默认运行入口。手动上传方案保留，不恢复DATA→CPU自动接力。

## 历史恢复点（2026-09-22）

以下状态以 `integration/INT-M2-UNIFIED@303a3fe184eb4f03f63b12c47e52e280a690ce53` 的集成内容为依据，不表示当前检出分支、`main` 或其他 A/B 并行任务均已完成。A `643d9c3039f5a1819e134ca900cbd583d471af98` 已确认整改产品 `3db305757d43b804f6ba63f59f663227bb2b5760` 的 LF、状态机、无环冻结、一次尝试消费及 proposal/tool 全部 `PASS`。按其唯一允许范围，已制作独立 diagnostic activation proposal 产品 `7fc8063c1292b274f571e5284fd13e81ef8d0900`，等待 A 审核。

activation proposal 为 2,456 bytes、SHA `5a953cf4...0561`，严格绑定前置产品/A 审核和原 proposal/tool/freeze module/model lock，生产 freeze 仍为 `None` 且不存在 activation 文件。专项 41 passed、联合 171 passed；全仓 1103 passed、1 xfailed、1 个既有 GBK warning。真实权重诊断、state dict 修复、最终/生产 activation、第二次 smoke 和正式训练均未授权；下一步见[activation proposal 审核清单](../../docs/handoffs/a-claim-type-state-dict-diagnostic-activation-proposal-review-2026-09-22.md)。

后续所有 A/独立审阅审核清单统一提交到 GitHub 仓库的 [`docs/handoffs/`](../../docs/handoffs/README.md)，推送并核验远端完整 SHA 后再交接；不得仅提供本地文件地址。私有素材继续留在 Git/Git LFS 外，清单只登记 Drive 标识、大小、哈希、上传状态和用途边界。

## 文档阅读顺序

另有[第一批手拍产品8Case与人脸13Case准入待审交接](../../docs/handoffs/first-batch-hand-face-formal-review-2026-09-13.md)，三份私有ZIP已上传；不与隔离的小红书19组混淆，尤其人脸展示许可仍待确认。

正式素材准备：[22例合成候选准入待审包与Drive上传回执](../../docs/handoffs/synthetic-formal-material-review-2026-09-13.md)，含逐例审核单，尚未获正式许可/标签/盲测冻结，不作为正式指标或提交包。

数据来源更正：原19个“成员手拍”Case的43图实际为无原帖链接的小红书下载素材，当前隔离。Case加载报 `SOURCE_QUARANTINED` 或提交图片检查报 `source_quarantined` 时，不通过改名或改来源字段绕过；见[门禁范围与核验记录](../../docs/implementation_records/source-quarantine-gate-2026-09-13.md)。原图和历史审核保留，正式新增0。

1. [赛事要求与验收清单](../../competition_requirements/赛事要求与验收清单.md)：上位约束和交付验收，所有方案必须服从它。
2. [产品范围](../../docs/product_scope.md)：冻结 MVP 输入、输出、非目标和弃权边界。
3. [比赛适用开源模型选型总表](../../docs/比赛适用开源模型选型总表.md)：模型名称、主选/备选状态和许可结论的唯一选型源。
4. [模型过时与性能审查（2026-08）](../../docs/模型过时与性能审查_2026-08.md)：解释模型取舍所依据的性能、工程和许可证证据。
5. [美妆内容联合取证 Agent 技术路线](../../docs/美妆内容联合取证Agent技术路线.md)：逐步开发手册、学习地图、两人分工和验收标准。
6. [数据与运行合同](../../docs/数据与运行合同.md)：冻结 Case、Evidence、Report、Run 和 DatasetManifest 的字段与状态。
7. [模型清单](../../MODEL_MANIFEST.md)与[数据卡](../../DATA_CARD.md)：分别记录模型合规门禁和数据能力边界。
8. [两人团队可落地操作手册](../../docs/两人团队可落地操作手册.md)：本地搭建、服务器训练评测、两人分工、每日操作和故障处理的执行依据。
9. [项目执行看板](../../docs/项目执行看板.md)：绝对日期、任务编号、文件锁、验收物和当前状态。
10. [服务器实验合同](../../docs/服务器实验合同.md)：冻结每次训练、推理和评测必须保存的配置、版本、指标与产物。
11. [环境与依赖要求](../../docs/环境与依赖要求.md)：冻结成员 A 本地应用、成员 B 服务器环境及隔离大模型服务的安装验收规则。
12. [四分钟现场演示脚本](../../docs/demo/int-m2-live-demo-runbook-2026-09-11.md)：按时间轴展示输入、八模块台账、证据、建议、方法边界与故障降级。
13. [三分钟录屏分镜与口播](../../docs/demo/int-m2-recording-storyboard-2026-09-14.md)：内部候选稿，区分预跑/现场/fixture；尚未录制或公开，禁止使用仅获内部准备许可的私有素材。

## 当前统一模型组合

| 模块 | 正式首选 | 备选或研究对照 |
|---|---|---|
| Agent 主模型 | Qwen3.5-9B 4bit | Qwen3.5-4B；MiniCPM-V 4.6 兜底；Qwen3-VL-8B 兼容备选 |
| OCR | PP-OCRv6 | PaddleOCR-VL 处理复杂长图 |
| 前后图人脸对齐 | MediaPipe Face Landmarker | InsightFace 预训练模型仅研究对照，不做身份识别 |
| 局部篡改定位 | IML-ViT | 自训 SegFormer/ConvNeXT；TruFor、RITA 仅研究对照 |
| 全图 AIGC | CO-SPY + AIDE | UniversalFakeDetect 做成熟基线 |
| 文案核验 | 规则 + BGE-M3 检索 + Qwen3.5 复核 | 标签充足后 MacBERT 宣称分类；Qwen3.5 LoRA 后期增强 |
| 评论异常 | BGE-M3 + HDBSCAN + 时间/评分/账号统计 | 数据充分后使用 CARE-GNN |
| 图文一致性 | SigLIP 2 粗筛 + Qwen3.5 复核 | Chinese-CLIP 对照 |
| 风险融合 | 版本化规则 | 完整案例标签充足后 Logistic Regression / LightGBM + 校准 |

## 运行档位

本端离线评测准备：[评论阈值诊断器运行与数据合同](../../docs/implementation_records/review-threshold-diagnostics-2026-09-13.md)。只作候选阈值/正常促销误报诊断，不修改运行阈值，不解锁正式指标。

已有 Run 产物可经[评论分数来源核验与缺分数导出](../../docs/implementation_records/review-score-export-2026-09-13.md)生成输入 JSONL 和哈希回执，再进行候选诊断；不用人工抄写分数或把失败当正常。

| 档位 | 运行位置 | 用途 |
|---|---|---|
| `local_fixture` | 两台本地电脑 | 前后端开发、固定回归报告，不伪装为真实检测 |
| `local_fallback` | 两台 8GB 显存本地电脑 | 断网演示、4B/轻量模型和获准的预计算保底 |
| `server_standard` | 预计 RTX 5090 32GB Linux 服务器 | 9B Agent、完整视觉链、训练、批量推理和正式评测 |

前端和公开 API 不随档位改变；模型通过统一 Adapter 产生 Evidence。服务器配置在首次实测前只是假设，不能标记为已批准。

## A-API-01 本地启动

### API 与前端统一启动（推荐）

在项目 Python 环境中先执行统一预检；它检查 Python/Node/pnpm、API/前端文件、
`node_modules` 和默认端口，不会安装依赖或接管已有服务：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py --preflight-only
```

通过后用同一入口启动 FastAPI 和 Vite，并在退出时回收本轮创建的两个子进程：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py
```

若 5173 已被已有前端使用，可传 `--web-port 5174`；启动器会同步设置 Vite 的 API
代理目标。终端输出 `status=ready` 和实际 URL 后再打开页面。默认仍是明确标注的
`local_fixture`；真实八模块档必须额外传 `--env-file` 和 `--case`，并先通过下文既有
真实模型预检。详见[统一启停记录](../../docs/implementation_records/int-m2-demo-stack-launcher-2026-09-12.md)。

`local_fallback` 案例页提供 `case_smoke_001/004/012/011` 四个全合成预置输入，分别覆盖
局部皮肤编辑、拍摄可比性、临床语境和人脸几何。预置输入会在启动预检中核对 Case
合同和每张图片的 SHA-256；可单独执行：

```powershell
& '<Python 3.11 路径>' scripts/validate_offline_presets.py
```

四案已在同一冻结八模块配置下完成本机真实 HTTP 运行和展示安全审计。它们不是预计算
结果或效果评测集，详见[四案例离线保底记录](../../docs/implementation_records/int-m2-offline-presets-2026-09-12.md)。

API 默认提供 FastAPI + SQLite 的 `local_fixture` 闭环。使用成员 A 已验证的 Python 3.11 环境启动：

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m uvicorn services.api.app:app --host 127.0.0.1 --port 18080
```

另开一个 PowerShell 验证健康状态：

```powershell
Invoke-RestMethod http://127.0.0.1:18080/health
```

默认数据库为仓库根目录下被 Git 忽略的 `trustlens.db`。需要改变位置时，在启动进程前设置完整的 SQLAlchemy 异步 URL：

```powershell
$env:TRUSTLENS_DATABASE_URL = 'sqlite+aiosqlite:///D:/trustlens-data/trustlens.db'
```

API-01 固定提供以下接口：

```text
GET  /health
POST /api/cases
POST /api/cases/upload
GET  /api/cases/{case_id}
POST /api/cases/{case_id}/analyze
GET  /api/runs/{run_id}
GET  /api/runs/{run_id}/evidence
GET  /api/runs/{run_id}/report
```

`POST /api/cases` 接收符合 Case 1.0 合同的 JSON。默认 `analyze` 同步生成明确标注为 `demo_fixture` 的 Evidence 1.1 和 Report 1.0，只用于接口、数据库和 UI 联调，不读取图片内容，也不代表真实模型判断。

`POST /api/cases/upload` 接收一个只含根目录 `case.json` 与被引用图片的 ZIP，或 `case_json` 表单字段加 1—6 个图片文件。上传在临时目录完成路径、压缩比、图片解码、像素、敏感 EXIF 和原始字节 SHA-256 校验后才原子发布到 `TRUSTLENS_DATA_ROOT/<case_id>`；失败不会覆盖已有 Case，也不会留下本次事务的半成品。

INT-M1 的本地真实运行档使用进程隔离的 PP-OCRv6 与 MediaPipe 环境。模型文件不进入 Git；启动前必须完成模型 SHA-256 门禁：

PP-OCRv6 的检测/识别模型共 11 个文件已由 `models/member-a-ocr-models.lock.json` 冻结；Backend 在 Paddle 初始化前核对完整文件集合、大小和 SHA-256，任何缺失、额外或篡改文件均拒绝加载。

```powershell
$env:TRUSTLENS_RUNTIME_PROFILE = 'local_fallback'
$env:TRUSTLENS_DATA_ROOT = 'data/cases'
$env:TRUSTLENS_ARTIFACT_ROOT = 'artifacts/int_m1_runtime'
$env:TRUSTLENS_DATABASE_URL = 'sqlite+aiosqlite:///./trustlens-int-m1.db'
$env:TRUSTLENS_REVIEW_PYTHON = '/path/to/miniforge3/envs/trustlens-a-py311/python.exe'
$env:TRUSTLENS_REVIEW_MODEL_DIR = '/path/to/trustlens/models/bge-m3'
$env:TRUSTLENS_REVIEW_DEVICE = 'cuda'
$env:TRUSTLENS_CO_SPY_ENABLED = 'true'
$env:TRUSTLENS_CO_SPY_PYTHON = '/path/to/trustlens/envs/co-spy/python.exe'
$env:TRUSTLENS_CO_SPY_SOURCE_ROOT = '/path/to/trustlens/model_sources/CO-SPY'
$env:TRUSTLENS_CO_SPY_MODEL_ROOT = '/path/to/trustlens/models/co-spy'
$env:TRUSTLENS_AIDE_ENABLED = 'true'
$env:TRUSTLENS_AIDE_PYTHON = '/path/to/trustlens/envs/aide/python.exe'
$env:TRUSTLENS_AIDE_SOURCE_ROOT = '/path/to/trustlens/model_sources/AIDE'
$env:TRUSTLENS_AIDE_CHECKPOINT = '/path/to/trustlens/models/aide/progan_train.pth'
$env:TRUSTLENS_IML_VIT_ENABLED = 'true'
$env:TRUSTLENS_IML_VIT_PYTHON = '/path/to/trustlens/envs/iml-vit/python.exe'
$env:TRUSTLENS_IML_VIT_SOURCE_ROOT = '/path/to/trustlens/model_sources/IML-ViT'
$env:TRUSTLENS_IML_VIT_CHECKPOINT = '/path/to/trustlens/model_cache/iml-vit/iml-vit_checkpoint_casiav2_20231014.pth'
$env:TRUSTLENS_XMODAL_ENABLED = 'true'
$env:TRUSTLENS_XMODAL_PYTHON = '/path/to/miniforge3/envs/trustlens-a-py311/python.exe'
$env:TRUSTLENS_XMODAL_SIGLIP_MODEL = '/path/to/trustlens/model_cache/siglip2-so400m-patch14-384'
$env:TRUSTLENS_XMODAL_QWEN_MODEL = '/path/to/trustlens/model_cache/qwen3.5-4b'
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m uvicorn services.api.app:app --host 127.0.0.1 --port 18080
```

宣称核验 RAG 默认关闭；启用时在上面的代码块中补充 `TRUSTLENS_RAG_ENABLED=true`、`TRUSTLENS_RAG_PYTHON`、`TRUSTLENS_RAG_KB_ROOT` 和 `TRUSTLENS_RAG_MODEL_ROOT`。模型根目录必须包含冻结的 `bge-m3`、`bge-reranker-v2-m3` 与 `qwen3.5-4b`。

真实档固定使用 `trustlens-a-py311` 运行 PP-OCRv6，使用 `trustlens-mediapipe` 运行 MediaPipe；当 Case 含评论时，还会用独立配置的 Python 环境运行 BGE-M3 + HDBSCAN 评论取证。宣称 RAG、CO-SPY、AIDE 和跨模态默认关闭，只有在模型权重、专用 Python 环境及锁定资源均可用时才通过上述开关启用。宣称 RAG 在基础图文解析后执行；跨模态随后读取同一 Run 的 OCR、FACE、可选 RAG/AIGC/评论 Evidence。所有 Evidence 使用同一个 `run_id`；任一 Runner、合同或 Artifact 哈希校验失败时拒绝持久化，并清理本次正式 Artifact 目录。RAG、评论、AIGC 和跨模态分数均不得当作造假概率，相关模型也不做简单概率累加。

八模块环境配置完成后，先复制不含密钥的 J 盘示例并按演示机调整本地路径；`*.local.env` 已被 Git 忽略：

```powershell
Copy-Item configs/int_m2_full.example.env configs/int_m2_full.local.env
```

先执行独立预检。runner 会先拒绝 env 文件中的 token/password/private-key 类非空配置和带账号凭据的数据库 URL，错误仅报告键名而不回显值；随后检查 Case/data root 对应关系、`local_fallback` 运行档、所有已启用模块的文件和目录，以及 PP-OCRv6 完整文件集哈希。成功时输出 `DEMO_PREFLIGHT_PASSED` 和 `OCR_REVISION`，不会启动模型推理：

```powershell
& '<Python 3.11 路径>' scripts/run_real_http_smoke.py `
  --env-file configs/int_m2_full.local.env `
  --case data/cases/case_smoke_001/case.json `
  --preflight-only
```

预检通过后，再通过应用内 HTTP 路由保存一次可复核快照。同一数据库中已有内容完全一致的 Case 会安全复用，内容不同仍拒绝：

```powershell
& '<Python 3.11 路径>' scripts/run_real_http_smoke.py `
  --env-file configs/int_m2_full.local.env `
  --case data/cases/case_smoke_001/case.json `
  --output artifacts/int_m2_http_snapshot.json
```

随后核验合同、引用和每个 Evidence 附件的 SHA-256，并检查数据是否已具备正式指标条件。`--artifact-root` 必须与生成快照时的 `TRUSTLENS_ARTIFACT_ROOT` 相同；输出中的工程可靠性通过不等于检测准确率通过：

```powershell
& '<Python 3.11 路径>' scripts/evaluate_evidence_runs.py `
  --manifest data/dataset_manifest.jsonl `
  --dataset-root data `
  --snapshot artifacts/int_m2_http_snapshot.json `
  --artifact-root artifacts/int_m2_runtime `
  --output artifacts/int_m2_evaluation_readiness.json
```

正式标签文件存在且已验证时，在上述命令中额外加入 `--ground-truth data/evaluation_ground_truth.jsonl`；未提供或标签验证失败时不会依据 Manifest 自动解锁效果指标。当前 smoke 集只有全合成 `manipulated` 单类，掩码均为 `weak_polygon_v1`，因此评测器会将分类准确率、Pixel IoU、真实域泛化、宣称核验准确率和评论真实性准确率标为 `blocked`，并保持对应效果指标为 `null`。

预跑快照用于演示或录屏前，再运行展示安全审计。它会复用合同、引用和 Artifact 哈希门禁，并拒绝绝对本机路径、私有目录、凭据字段、fixture Evidence、fallback 或未阻断的正式指标：

```powershell
& '<Python 3.11 路径>' scripts/audit_demo_snapshot.py `
  --manifest data/dataset_manifest.jsonl `
  --dataset-root data `
  --snapshot artifacts/int_m2_http_snapshot.json `
  --artifact-root artifacts/int_m2_runtime `
  --expected-modules 8 `
  --output artifacts/int_m2_demo_snapshot_audit.json
```

推送或交接发布分支后，再执行仓库发布审计。该命令以失败关闭方式核对工作树、
预期分支、本地上游快照、GitHub 实际远端 HEAD、10 MiB 单文件上限、必需发布
文档，并拒绝把 env、数据库、模型权重、私有 intake 或运行 Artifact 纳入 Git：

```powershell
& '<Python 3.11 路径>' scripts/audit_repository_release.py `
  --expected-branch main `
  --verify-remote `
  --output artifacts/int_m2_repository_release_audit.json
```

只有报告顶层 `status` 为 `passed` 且 `failed_checks` 为空，才能把当前 HEAD 记录为
远端交接闭合点。此审计不创建 PR、不合并分支，也不上传被忽略的本地产物。

已有真实快照可先汇总为压力测试基线。汇总器按运行档、模块顺序和完整模型锁自动拆分配置，避免把不同模型或不同模块数混算；不足 20 次同配置运行时，P50/P95 只作为描述值，`formal_performance_claim_allowed` 保持 `false`。Run 合同没有峰值显存字段，因此报告会明确记录显存尚未采集：

```powershell
& '<Python 3.11 路径>' scripts/summarize_run_performance.py `
  --snapshot artifacts/int_m2_http_snapshot_01.json `
  --snapshot artifacts/int_m2_http_snapshot_02.json `
  --minimum-runs 20 `
  --output artifacts/int_m2_local_run_performance.json
```

当前同一冻结八模块 `local_fallback` 配置已完成 20 次串行 HTTP 运行，结果与边界见 [八模块真实 HTTP 20 次稳定性](../../docs/implementation_records/int-m2-full-http-stability-2026-09-11.md)。本机 P50/P95 不能替代服务器档、并发吞吐或正式效果指标。

跨模态长尾已拆分为模型加载、SigLIP 推理和 Qwen 生成；384 缩放在跨 Case 复验中不稳定，当前不作为生产优化。详见 [跨模态长尾分段剖析](../../docs/implementation_records/int-m2-xmodal-latency-profile-2026-09-11.md)。

1000 评论本地压力样例可从已有合成 Case 确定性构建，再调用正式 BGE-M3 + HDBSCAN Adapter。`--metrics-output` 记录包含模型加载、编码、聚类和 Evidence/Artifact 生成的墙钟耗时，以及 CUDA PyTorch 峰值分配显存；它是单机单次记录，不替代连续 20 次门禁：

```powershell
& '<Python 3.11 路径>' scripts/build_review_stress_case.py `
  --base-case data/cases/case_smoke_001/case.json `
  --count 1000 `
  --output-dir artifacts/review_stress_1000

& '<Python 3.11 路径>' scripts/run_review_adapter.py `
  --case artifacts/review_stress_1000/case.json `
  --run artifacts/review_stress_1000/run.json `
  --case-root artifacts/review_stress_1000 `
  --output-root artifacts/review_stress_1000/output `
  --model-dir '<冻结的 bge-m3 目录>' `
  --device cuda `
  --evidence-id EV_REVIEW_STRESS_1000 `
  --created-at '<带时区的 ISO-8601 时间>' `
  --output artifacts/review_stress_1000/evidence.json `
  --metrics-output artifacts/review_stress_1000/metrics.json

& '<Python 3.11 路径>' scripts/run_b_model_stability.py review `
  --iterations 20 `
  --warmup-iterations 2 `
  --case artifacts/review_stress_1000/case.json `
  --model-dir '<冻结的 bge-m3 目录>' `
  --device cuda `
  --output artifacts/review_stability_1000x20.json
```

最后一个命令在同一已加载模型上测量 1000 条评论的连续分析，输出 P50/P95、失败率、输出指纹数和 PyTorch 峰值分配显存；模型加载由预热阶段完成，因此该耗时不能与包含冷启动的单次 Adapter 墙钟时间混用。

## A-UI-01 本地启动

前端使用 Node.js `24.18.0` 和 pnpm `11.20.0`。先按上一节在 `18080` 端口启动 FastAPI，再打开第二个 PowerShell：

```powershell
Set-Location web
pnpm.cmd install --frozen-lockfile
pnpm.cmd openapi:types
pnpm.cmd dev
```

浏览器访问 `http://localhost:5173`。Vite 会把 `/health`、`/api` 和只读 `/dataset` 代理到 `http://127.0.0.1:18080`，因此开发期不需要扩大 FastAPI CORS。页面包含：

- `/`：创建合规的合成 fixture Case；
- `/analysis/{run_id}`：读取并轮询 Run；
- `/reports/{run_id}`：展示结构化 Report、Evidence、Artifact 路径和 SHA-256；
- `/replays`：列出已配置且逐文件验证通过的预跑真实快照；
- `/replays/{run_id}`：只读回放真实 Run 模块台账、Report/Evidence/Artifact，并持续标注不是现场推理；
- `/method`：展示当前运行档、数据和适用边界。

需要启用私有预跑回放时，从仓库根目录显式传入已解压交接目录；该目录不得进入 Git/Git LFS：

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' scripts/run_demo_stack.py `
  --replay-root '/path/to/workspace/private_intake/<handoff-directory>'
```

启动器会先验证 Manifest、精确成员集合、snapshot/Artifact SHA-256、合同引用和隐私门禁，并实际解析 JSON、PNG/JPEG/WebP 与安全 SVG。Artifact 响应直接返回最后一次哈希与内容检查通过的同一份字节，避免校验后替换窗口；任一失败都不会开放快照。

FastAPI 合同变化后，先从仓库根目录重新导出，再生成 TypeScript 类型：

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' scripts/export_openapi.py
Set-Location web
pnpm.cmd openapi:types
```

前端质量门禁：

```powershell
pnpm.cmd test
pnpm.cmd lint
pnpm.cmd build
```

当前图片仅是项目内部合成 fixture 的场景预览。`demo_fixture` 不读取图片像素，报告中的风险分数不是造假概率，也不能用于模型效果声明。

### 文本变体预览

在正式 `B-DATA-300`、split 和标签冻结前，可以先生成不进入正式评测的确定性文本变体，验证 Manifest、字符映射和 span 映射合同：

```powershell
& '<Python 3.11 路径>' scripts/build_text_variant_preview.py `
  --data-root data `
  --output-dir '<D盘输出目录>'

& '<Python 3.11 路径>' scripts/validate_text_variant_preview.py `
  --data-root data `
  --output-dir '<D盘输出目录>'
```

预览记录固定为 `split=unassigned_preview`、`formal_admission=false` 和 `label_inheritance=not_approved`，不能计入 200 条正式文本变体、训练集或效果评测。正式扩展必须等待冻结的父 Case、split 和标签继承结论。

## 文档维护规则

1. 赛事规则变化时，先更新赛事验收清单，再检查其余文档。
2. 模型发生替换时，先更新模型总表，再更新性能审查和技术路线。
3. 技术路线只描述如何实现，不另行发明一套模型首选名单。
4. 所有正式模型必须记录代码许可证、权重许可证、训练数据限制、版本或 commit、下载地址和哈希。
5. 未明确允许比赛展示、源码提交或权重再分发的模型，只能作为研究对照。
6. 提交前再次核对天池规则、文件限制、现场硬件和保密要求。

## 当前实际状态

- 已完成：赛事约束、模型选型、性能审查、双环境技术路线、两人操作手册、执行看板、服务器实验合同、15 组全合成视觉素材整理，以及 12 个通过合同/哈希/解码校验的冒烟 Case 初稿。
- 已完成：A-API-01 的 FastAPI + SQLite `local_fixture` 接口闭环，以及 A-UI-01 的 React 四页 fixture 工作流。
- 已完成：INT-M1 在 `case_smoke_011` 上通过真实 PP-OCRv6 + MediaPipe 进程隔离调度、同 Run Evidence/Report 持久化、4 个 Artifact 哈希复核、修正后重试、A 端桌面/手机视口验收，以及 B 对路径安全和 Artifact 所有权的定向复验；当前冻结范围标记为 DONE。
- 已接入：MediaPipe before/after、IML-ViT、CO-SPY ProGAN fusion 和 AIDE 均有本地正式 Evidence 1.1 Adapter；IML-ViT 输出哈希闭合的 `mask + raw_output`，两个 AIGC 分类器输出确定性 raw Artifact、可还原预处理链及独立资源记录。
- 已接入并真实联跑：SigLIP 2 + Qwen3.5 跨模态 Adapter 可通过显式开关加入 INT-M2 同一 Run，读取前序 OCR、FACE、RAG、IML-ViT、AIGC 与评论 Evidence，并独立生成 `cross_modal` Evidence 与双 Artifact；冻结 SigLIP 2 快照已恢复到 J 盘并通过锁文件校验。
- 已接入并真实冒烟：BGE-M3 + reranker + Qwen3.5 宣称核验可通过显式开关加入同一 Run，生成正式 `claim_verification` Evidence 与双 Artifact；本机冻结三模型运行 `fallback_count=0`，`not_found` 保持证据不足而不误写成宣称为假。
- 已完成：`case_smoke_001` 八模块真实 HTTP 联合冒烟，8 份 Evidence、14 份 Artifact 全部哈希闭合；跨模态读取 7 份同 Run 上游 Evidence，模型未降级并安全输出 `unknown`。
- 已完成：INT-M2 报告页的多 Evidence 台账展示；每条证据明确显示方法、模型版本、校准状态、关系结论、目标、阈值版本与 Artifact，评论证据可追溯到待核查 Comment ID 和原因。桌面与 390px 移动端已做实际浏览器验收。
- 尚未完成：300 个独立主案例、700 个同组变体、服务器权限/硬件实测和最终评测。
- `data/source_material/synthetic_image_pairs_v1/` 只是视觉联调素材：基准图也为 AI 合成图、没有像素掩码，不能作为“自然真实图 vs AIGC 图”的性能证明。
- `data/cases/` 的 12 例属于 `smoke_v1` 合同联调集；其中掩码是宽松弱标注，只用于定性定位和 Adapter 冒烟，不得用于 Pixel-IoU、Pixel-F1 或训练金标准。

## 统一里程碑

**里程碑 0：空管道贯通。** 上传一个案例后生成 `case_id`、真实 Run 状态和固定示例报告，两台电脑按 README 均能启动。

**里程碑 1：12 个完整冒烟案例 + 一条真实证据链。** 每个案例至少包含正文、图片、评论/缺失标记、元数据和标签；局部篡改案例必须有掩码。首条真实链路为：

```text
上传案例 → PP-OCRv6 解析 → 一条视觉链 + 一条宣称链 + 基础评论链
→ 统一 Evidence → 版本化规则融合 → 证据看板与处理建议
```

在里程碑 1 跑通、本地保底与服务器标准档实测通过前，不开始大规模造数据、正式微调、GNN 或多 Agent 自由协商。具体任务与截止日期以执行看板为准。
