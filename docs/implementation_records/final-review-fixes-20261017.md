# 最后审查问题闭环（2026-10-17）

分析计算完成后，数据库 save/flush 或 commit 失败原先直接传播，客户端无法找回结果，附件登记也没有收尾。现在端点保留原始异常日志和异常链，回滚当前数据库会话，并按独立回读结果处理：

- commit 尚未开始，或新会话确认 Run、Report、Evidence 全部缺失：仅回滚 runner 登记的本请求新建附件，返回 503 `ANALYSIS_PERSISTENCE_FAILED`，消息包含原 Run ID。
- commit 已完成但确认丢失，独立回读的完整快照与本次结果相同：保留附件、结束登记并返回原 Run，不重新计算。
- 独立回读失败或快照不一致：保留附件、结束登记，返回 503 `ANALYSIS_COMMIT_UNKNOWN`。不将未知提交包装成功，不删除已有共享附件，不生成伪造的成功/历史记录。

默认 4B 重试成功的运行台账同时修正：从 SHA 校验后的 raw review 中读取 attempts，写入 retry_count=max(attempts-1,0)。拒绝布尔、负数等非法次数；fallback 可为 0 次，正常成功必须至少 1 次。未改动冻结 9B 单次生成和预算合同。

前端功效宣称核验状态只依赖 claim_verification_rag；单独完成 OCR 时显示“未执行／本轮未启用”，不会显示功效核验已完成。

## 验证

- 定向 CPU 测试 43 passed：真实临时 SQLite，合成 runner 和附件；覆盖 save/flush 失败、commit 失败、提交完成但 ack 丢失、回读失败/不一致、正常持久化、共享附件保护、单图完整状态流、raw hash 与次数校验、回放门禁。未启动监听服务或模型。
- 前端 AnalysisPage 9 passed；新增两例在修复前为 1 failed/8 passed，修复后 9 passed。
- Ruff 与 git diff --check 通过。Astra high 聚焦复查未发现新的实质问题。
- 执行日志在工作区 `output/final-review-20261017-r1/`；记录的是 CPU 合成故障注入，不是实际模型推理。

实际启动助手 `output/launcher-deploy-20261017-r1/connect_local.py` 使用已有 start_web.mjs；其 Vite root 指向 `worktrees/single-image-xmodal-integration-20261015/web`，即本次修复目录。另一工作树仅提供 node_modules，不提供页面源码。

## 剩余边界

本次仅整理本地提交，不推送、合并或重新部署。服务器启动工具仍为 dbd8de0 部署；远端 main 为 c8fa789，不能当成已同步本补丁。问题在本地关闭后，剩余的是代码/部署版本冻结、最终材料与官方当前要求确认，以及新版本 GPU 端到端复验。既有 67091229 的单次真实验收不改记为本提交通过。
