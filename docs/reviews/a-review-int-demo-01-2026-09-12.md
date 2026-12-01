# A 独立彩排 INT-DEMO-01 四分钟离线/预跑流程

- 被审基线：`integration/INT-M2-UNIFIED@dd255fe4ea7dc9545e690ab467dad056cd10a3a3`
- 当前远端复核：`integration/INT-M2-UNIFIED@6b1c39de45583af64b5c4eecade0d2e837451efb`
- 结论：`CHANGES_REQUESTED`
- P1：1
- 视觉验收：用户已在应用内浏览器人工检查当前 fixture 页面，确认页面和内容无明显问题；本轮未保存自动截图证据。

## 已通过

- `run_demo_stack.py --preflight-only --api-port 18080 --web-port 5174`：Python、Node/pnpm、前后端依赖、端口和四个离线案例均通过。
- 本机 fixture 栈成功达到 ready；实际完成 Case → Analyze → Run → Evidence → Report API 链。结果明确为 `local_fixture`、`demo_fixture_v1`、`insufficient`，1 条 `demo_fixture` Evidence，没有冒充像素模型结果。
- 前端 `16 passed`，ESLint 和 Vite production build 通过。
- 已下载的真实 Run 交接包解压为 17 个成员；对 `snapshot.json + runtime/artifacts` 重跑快照审计，七项全部 passed：8 模块、8 Evidence、14 Artifact、零业务 fallback、无 fixture Evidence、敏感信息 0、正式指标 blocked。

## P1：预跑真实 Run 无正式导入/回放入口

四分钟脚本要求模型超时后“切换到同配置预跑 Run”，交接包也已提供完整 snapshot 与 Artifact；但仓库没有把该包导入独立 Demo SQLite/API 的命令、API 或只读回放页面。现有 UI 只能：

1. 用 `local_fixture` 新建并分析，得到明确的 fixture 报告；或
2. 在模型环境完整可用时发起新的 `local_fallback` 真实推理。

因此 A 虽能离线审计真实快照，却不能从案例页无手改 URL 地打开它的 Run/Report/Artifact，故障降级话术当前不可操作，四分钟“预跑真实结果”路径不能签署通过。

验收条件可二选一：

- 增加 fail-closed 导入器：先校验交接 Manifest、成员集合、snapshot 与 Artifact 哈希，再把 Case/Run/Evidence/Report 以单事务写入专用 Demo DB，并原子发布 Artifact；冲突/失败可重试；或
- 增加只读 snapshot viewer，直接消费已验证目录，并在页面显著标注“预跑真实快照，不是现场推理”，绝不复用 fixture 标识。

两种方案都需覆盖篡改拒绝、重复导入/冲突、半成品回滚、Artifact URL 和隐私扫描，并补一条从案例/历史入口进入报告的真实 UI 测试。

## 视觉彩排边界

本轮应用内浏览器自动截图控制连续两次因 Windows helper 初始化失败而中止；按 UI 审计规则，未把 API/测试结果冒充截图验收。用户随后在当前页面完成人工查看，确认页面和内容无明显问题。当前页面内容是明确标识的 `local_fixture` 流程平替，不读取图片像素，不代表真实模型检测。

人工确认关闭了当前 fixture 页面的可见性顾虑，但不替代预跑真实 Run 的导入/回放验收，因此本项总结论仍为 `CHANGES_REQUESTED`。修复上述 P1 后还需 A 与用户共同计时，保存桌面与 390px 视口截图，核对未校准分数、`not_found/insufficient`、评论定位和预跑/fixture/实时三种口径。
