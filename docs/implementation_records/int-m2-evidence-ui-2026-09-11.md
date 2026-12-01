# INT-M2 Evidence 展示与可追溯评论定位

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 状态：前端多 Evidence 展示验收已关闭；完整联合 Demo 尚未关闭。

## 本轮实现

1. 报告页把 Evidence 改为顺序明确的取证台账，同一维度的多条证据不再挤成一行文本。
2. 每条 Evidence 显示检测方法、模型和版本、Evidence ID、证据强度、目标、关系结论、阈值版本、Artifact 路径及 SHA-256。
3. 分数根据合同字段标为“未校准排序分”或“校准风险分”；页面总分改称“综合风险指数”，并明确它不是造假概率。
4. 评论 Evidence 读取 `review_signal_presentation`：展示待核查 Comment ID、信号原因和范围；没有高亮信号时仅说明审阅范围，不把主题簇自动解释为异常。
5. 增加 CO-SPY、AIDE、BGE-M3 + HDBSCAN 同页展示回归测试，并补充站点图标，消除缺失 favicon 的浏览器资源告警。
6. Run 状态页补齐模块状态语义：`fallback_completed` 和 `partial_failed` 使用琥珀色“降级完成”提示，`failed` 使用红色失败提示，`queued/running/skipped/timed_out` 不再错误复用绿色完成图标。
7. 降级结果的下一步区域明确提示“核对证据限制后再作判断”；同时补上 Testing Library 的显式 DOM 清理，避免前端用例之间残留页面造成假阳性。
8. 模块台账补齐开始/结束时间、重试次数、fallback 事实和输出 Evidence ID，使现场演示中关于运行可追溯性的讲解与页面实际内容一致。

## 验证

- 前端测试：3 个测试文件、12 项测试通过（含降级完成与失败状态回归）。
- ESLint：通过。
- TypeScript + Vite 生产构建：通过。
- 浏览器实测：完成 fixture 创建、分析、报告读取全流程；桌面 1250×1250 与移动端 390×844 均无横向溢出或遮挡。
- 本地验收截图：`output/playwright/int-m2-report-desktop.png`、`output/playwright/int-m2-report-mobile.png`。该目录被 Git 忽略，只保存为本机复核证据。
- 降级状态增量又以包含长模型版本、ISO 时间和长 Evidence ID 的临时布局响应复核：桌面与 390×844 均可读，390px 的 `documentScrollWidth=375 < innerWidth=390`，控制台 0 error/0 warning。截图为 `output/playwright/int-m2-run-degraded-desktop.png` 与 `output/playwright/int-m2-run-degraded-mobile.png`。

## 适用边界

- 浏览器实测使用 `local_fixture/demo_fixture_v1`，只证明真实 API/UI 工作流和展示结构可运行，不证明任何模型检测效果。
- 降级状态增量的浏览器复核使用临时 mock Run，只验证长字段、状态颜色和响应式布局；不作为 FastAPI、合同或模型运行证据。
- CO-SPY、AIDE 和评论的多 Evidence 同页展示由合同级前端测试覆盖；本轮没有重新运行一次包含全部模型的 HTTP 联合链。
- 本次状态页增量未改 Python 模型、Adapter、融合或存储代码；Python 最新全量结果记录在同期实施记录中，不重复以本次前端验证冒充重跑。

## 下一步

1. 将已验收的 RAG 与跨模态 Evidence 接入 INT-M2 统一调度和同一 Run。
2. 处理 IML-ViT 独立分支的版本盘点、门禁和迁入决策。
3. 在可用的组合模型环境中执行正常、风险、证据不足和部分失败四类真实 HTTP 流程，并保存可复核 Artifact。
