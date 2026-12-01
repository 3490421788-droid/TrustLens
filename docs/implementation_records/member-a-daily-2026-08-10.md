# 成员 A 2026-08-10 工作日志

> 当前分支：`a/A-UPLOAD-01`
> 当前任务：A-XMODAL-01 最终收口、A-UPLOAD-01 实施与首轮审查整改

## 今日完成

1. 拉取并通读 `b/B-REVIEW-A-XMODAL-01@a9e09fa867b14a5f9a8f2889a16bfb57241ccc35` 的独立审查报告；
2. 修复 SigLIP 图图结果可静默缺失：要求结果集合等于 Case 图片的全部无序二元组合；
3. 增加图文结果角色绑定：`ImageSimilarity.role` 必须等于对应 `CaseImage.role`；
4. 覆盖缺失 pair、反向重复 pair 和错误 role，均确保零 Qwen 调用、零 Artifact；
5. 将 CLI Evidence 输出冲突检查和 Artifact 所有权声明提前到模型加载前；
6. 实现 Evidence 与 Artifact 联合 claim/finalize：覆盖前备份，提交失败只回滚本次对象并恢复旧对象；
7. 增加预存输出保护、Evidence 写入失败、覆盖 replace 失败恢复和修正后无覆盖重试测试；
8. 同步实施记录和 B 定向复验交接，任务状态继续保持 `REVIEW`。
9. 使用冻结 SigLIP 2 与 Qwen3.5-4B 复跑真实 CLI，确认联合 claim/finalize 整改没有破坏正常模型链。

## 验证

```text
XMODAL 定向专项：19 passed
Python 正式全仓：352 passed
本轮 4 个 Python 文件 Ruff check：PASS
本轮 4 个 Python 文件 Ruff format --check：PASS
git diff --check：PASS
修复后真实 CLI：insufficient / risk_score=0.0 / fallback_used=false
真实 Artifact 哈希：2/2 一致
真实事务残留：0 个 .tmp / 0 个 .bak
```

## 状态与边界

- 两个 P1 已在 A 本机关闭；
- 等待将修复提交推送后，由 B 只做定向复验，不重开首轮已通过项目；
- B 给出 `PASS` 前，`A-XMODAL-01` 保持 `REVIEW`；
- 未创建 PR，未合并 `main`；模型权重和真实 Artifact 未进入 Git/Git LFS。

## A-XMODAL-01 第二轮并发 claim 整改

- 读取 `b/B-REVIEW-A-XMODAL-01@d00dba77768d35ce3ea07abf137d68232730a475`，确认 pair/role 和单事务 CLI 已通过，剩余活动 marker 可被 overwrite 接管；
- 将 Evidence 输出和 Artifact 目录分别绑定固定路径排他 claim，并使用同一 transaction token；
- 第二事务无论是否 `--overwrite`，只要任一 claim 活动就以 `PUBLICATION_IN_PROGRESS` 在模型前退出；
- finalize/rollback 必须重新核验两个 claim token，所有权丢失时不清理目标；
- 覆盖同 Artifact 但更换 Evidence 输出路径的交错事务、旧 marker、已发布未 finalize 和成功后重试均加入负向回归；
- 陈旧 claim 不自动超时或接管，只允许人工确认进程退出后恢复；
- 定向专项 `24 passed`，Python 正式全仓 `357 passed`，Ruff 与 diff 门禁通过；
- 冻结权重真实 CLI 回归通过，Artifact 哈希 2/2 一致，claim/tmp/bak 残留为 0；
- 继续保持 `REVIEW`，等待 B 最终定向复验。

## A-XMODAL-01 最终复验收口

- 拉取并核对 `b/B-REVIEW-A-XMODAL-01@a994c1167c067f488df87a908377e197f18e88ff` 的最终定向复验报告，结论为 `PASS`；
- B 确认活动双 claim 排他、模型前冲突拒绝、跨 Evidence 的 Artifact 排他、所有权丢失保护、释放后覆盖重试及零残留全部通过；
- B 复验记录为 XMODAL 定向专项 `24 passed`、Python 正式全仓 `357 passed`，Ruff check/format 与 `git diff --check` 通过；
- 当前冻结范围全部 P1 已关闭，项目看板中的 `A-XMODAL-01` 从 `REVIEW` 更新为 `DONE`；
- 本次只更新收口文档，没有修改实现代码，没有重新运行真实 GPU 模型链；
- 未创建 PR，未合并 `main`，模型权重和真实 Artifact 未进入 Git/Git LFS。

## A-UPLOAD-01 开始实施

- 从 `a/A-XMODAL-01@2cdb77d96f7423976088fa7ed76b25cace99ff6e` 创建独立分支 `a/A-UPLOAD-01`；
- 新增 `POST /api/cases/upload`，冻结 ZIP 与直接图片两种互斥输入模式；
- 完成路径、ZIP、符号链接、压缩比、图片格式/像素、敏感 EXIF、原始字节 SHA-256 和文件集合门禁；
- 完成暂存目录、数据库冲突、提交失败、既有目录和 claim 所有权回滚；
- 上传专项 `26 passed`，API `56 passed`，前端 `9 passed`，lint/build、Ruff 和本次文件隔离 mypy 通过；
- Python 测试 `380 passed`，另有 1 个与本次无关的历史 Windows ACL 测试失败；
- 当前 `A-UPLOAD-01=DOING`，等待 B 定向审阅；未推送 GitHub、未创建 PR、未合并 `main`。

## A-UPLOAD-01 首轮审查整改

- B 在本地 `b/B-REVIEW-A-UPLOAD-01` 给出 `CHANGES_REQUESTED`，指出嵌套 EXIF、校验/发布 TOCTOU、commit 结果误判、回滚债务与 claim token 暴露、非规范 ZIP 路径五类问题；B 报告和探针尚未提交远端，因此未登记虚构 SHA；
- claim 已移出 `/dataset` 对应的静态目录，并改为排他创建、严格 token 所有权和 `publishing/rollback_pending/commit_unknown` 持久化状态；
- Case、Manifest、图片及目录集合建立冻结快照，在发布前后和 commit 后复核完整 SHA-256 链；
- commit 异常改用独立数据库会话确认事实，已提交不删文件，未提交才回滚，无法确认保留现场；
- 嵌套 MakerNote 和路径别名均加入负向回归；目录删除失败可在下一请求安全恢复，claim 清理失败也无法经 `/dataset` 读取 token；
- 上传定向 `34 passed`、API `64 passed`、Python 全仓 `389 passed`、前端 `9 passed`；Ruff、mypy、ESLint、Vite build 和 `git diff --check` 全部通过；
- 当前 `A-UPLOAD-01` 更新为 `REVIEW`，等待 B 只针对五项整改定向复验；未创建 PR、未合并 `main`，本轮尚未提交或推送。
