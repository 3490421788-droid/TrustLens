# A 增量复验：INT-DEMO 预跑模块台账

- 日期：2026-09-13
- 远端分支：`integration/INT-M2-UNIFIED`
- 精确代码基线：`e0f6b8d77e3aedd01fa05e44996f47eaa2748690`
- 前置安全加固基线：`e82d81c0f658e0aa718c381c76c75c1e57d3114d`
- 范围：预跑报告中的只读 Run 模块台账与移动端长字段布局

## 变更原因

四分钟脚本要求在 0:30—1:15 展示同一 Run 的模块台账，但预跑路径原先从“预跑历史”直接进入报告，无法看到分析运行页。现在报告直接使用 replay payload 中已经逐文件校验过的冻结 `Run`，不切换到现场数据库，不触发轮询、推理或写操作。

## 请 A 复验

1. 从主导航“预跑历史”打开只读报告，无需手改 URL。
2. “预跑真实快照，不是现场推理”标签持续显示。
3. 报告顶部“预跑模块台账”显示 Run ID、Case ID、运行档、总耗时，以及八个模块的模型档、起止时间、重试、Fallback、输出 Evidence ID 和模块耗时。
4. 台账与下方 Report/Evidence 属于同一个 `run_id`；页面不请求 `/api/runs/{run_id}`，不轮询现场数据库。
5. 桌面 1280×720 和移动端 390×844 均检查长模型指纹、时间字段、状态与 Evidence ID，无重叠、裁切或横向滚动。

## B 侧验证

- Web：18 passed；ESLint 与 TypeScript/Vite production build 通过。
- 真实目录：8 个模块行全部出现，页面宽度 1280/1280 与 390/390。
- 390px 首轮发现长字段局部叠压，修复后 `.module-details` 内部溢出计数为 0。
- 两个视口浏览器控制台均为 0 error/0 warning；截图位于 Git 忽略的 `output/playwright/`。
- 四分钟脚本中的参考 Run 已统一为 `run_2d366bd28a0a46658edb27521f28fc8c`，与当前私有回放目录一致。

## 边界

- 本次只闭合讲解与 UI 的工程一致性，不替代 A 的四分钟独立计时与双视口验收。
- 不含真实 Run、Artifact、模型权重、原图、评论或凭据；这些内容不得进入 Git/Git LFS。
- 未校准分数不是造假概率，回放可读不等于检测效果通过。
- P2 与服务器事项不在范围内。

## ZIP 上传回执

- 文件：`a_retest_int_demo_replay_ledger_2026-09-13.zip`
- SHA-256：`f3cd2fa93521ec7927c94d634579ed2d26def2be78f3e66a3b2bfa6fb79268a9`
- 大小 / 成员数：27740 bytes / 11 个普通文件；ZIP 内 `MANIFEST_SHA256.txt` 全成员复算通过
- Google Drive“比赛数据”：文件 ID `1FcpbIAv27KPz4mG0UJCZRK9Xb2-WMqF0`
- Drive 回读：文件名、`application/zip`、27740 bytes、父目录 `[redacted]` 与上传 `success=true` 均一致
- 链接：<（私有分享链接已移除）>
- 共享权限：不修改
