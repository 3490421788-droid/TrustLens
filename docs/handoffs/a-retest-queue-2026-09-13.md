# A 复验队列：2026-09-13

请只基于远端 `integration/INT-M2-UNIFIED` 的下述最终完整 SHA 复验。本轮不要求创建 PR 或合并 `main`；A 的原审查明确允许用包含等价修复的新精确集成基线关闭 B-VISION 的分支同步问题。

## 精确基线

- 远端分支：`integration/INT-M2-UNIFIED`
- 最终完整 SHA：将在本文提交并远端回读后写入 ZIP 根目录 `BASELINE.txt`
- 前一代码点：`ebf49ff53ca8b4257bd3e159aad0532f25ca0a94`
- 该代码点已由 `git ls-remote` 回读，仓库发布审计 8/8 passed。

## 需要 A 复验的三项

### 1. B-VISION-01：IML-ViT mask/raw/Evidence 语义闭合

- 最终 PNG 必须为单通道 `L`、1024×1024；raw shape、阈值和五项统计字段必须与 Result 一致。
- 从最终 8-bit PNG 复算 min/max/mean/阈值面积占比，并按显式量化容差比对；矛盾时返回 `MODEL_OUTPUT_INVALID`，不发布正式 Artifact/Evidence。
- 重跑：

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest `
  tests/unit/adapters/test_iml_vit.py `
  tests/unit/reviews/test_a_review_queue_probes.py -q
```

### 2. B-REVIEW-01：Artifact 发布事务所有权

- 普通/overwrite 在模型执行前获取排他 claim；rollback/finalize 校验精确 token。
- 所有权切换后返回 `ARTIFACT_CLAIM_LOST` 并保留新 owner；覆盖失败恢复旧目录；正常成功无 claim/tmp/bak/journal 残留。
- 本 P1 关闭后任务仍保持 `DOING`：正式评论开发集、阈值校准、正常促销误报率和服务器档未完成。
- 重跑：

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest `
  tests/unit/adapters/test_publication.py `
  tests/unit/adapters/test_review_forensics.py `
  tests/unit/reviews/test_a_review_queue_probes.py -q
```

### 3. INT-DEMO-01：预跑真实快照只读回放

- 启动时及每次读取时校验 Manifest、精确成员集合、snapshot/Artifact SHA-256、合同引用、真实运行档、零 fallback/fixture 和隐私；任一变化失败关闭。
- 主导航“预跑历史”无需手改 URL 即可进入；页面必须持续显示“预跑真实快照，不是现场推理”。
- 受控 Artifact URL 只读取 Evidence 声明成员，未知 ID 404；源文件篡改后整个快照 409。
- 使用已通过 A 审核、无需重传的私有目录：`int_m2_a_handoff_run_2d366bd28a0a46658edb27521f28fc8c_2026-09-12/`。
- 预检命令：

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' scripts/run_demo_stack.py `
  --preflight-only --api-port 18080 --web-port 5174 `
  --replay-root '<A 机已解压私有交接目录>'
```

- 自动化重跑：

```powershell
& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest `
  tests/api/test_replays.py tests/api/test_openapi.py `
  tests/unit/demo/test_stack_launcher.py -q
Set-Location web
pnpm.cmd test
pnpm.cmd lint
pnpm.cmd build
```

- 自动化通过后仍请 A 与用户完成 4 分钟计时，以及桌面/390px 两个视口的实际视觉复验；该人工步骤未被单元测试替代。

## 已关闭或不纳入

- INT-M2 通用交接构建器：A 已判 `PASS`，不重复审。
- B-STRESS-01：A 已判 `PASS_WITH_NOTES`，看板转 `DONE`；逐轮延迟/指纹是明确延期的 P2，不纳入本轮。
- P2 Markdown 门禁继续延期。
- 私有 ZIP、真实 Run Artifact、模型权重和受限数据均不进入 Git/Git LFS。

## B 侧验证事实

- 两项 Adapter/事务专项：31 passed。
- Python 最终全仓：607 passed、1 xfailed；xfail 为已延期 P2。
- Web：18 passed；ESLint、TypeScript/Vite production build 通过。
- A 已通过的真实 Run 目录：8 模块、8 Evidence、14 Artifact，snapshot SHA-256 `31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`；实际预检与短启动 ready。

## 私有 ZIP 上传回执

- 文件：`a_retest_queue_2026-09-13.zip`
- ZIP SHA-256：`e9401ee53815079df1977f8d7e5bb9b1b1dda5815feae2da7bc01750a4baff3e`
- 大小/成员：12901 bytes / 9 个普通文件
- Drive 文件 ID：`1lrJ31pi4Q0xP_F0nnKmECGa1SYwSysxC`
- Drive 回读：文件名、`application/zip`、12901 bytes、父目录“比赛数据”均一致，上传 `success=true`
- 共享权限：未修改
