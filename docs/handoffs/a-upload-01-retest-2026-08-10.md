# A-UPLOAD-01 首轮问题定向复验交接

## 基线

- A 分支：`a/A-UPLOAD-01`
- 首轮冻结基线：`f1879c8ac173e84a1019e1dd9c1e0b280a1a1229`
- 整改提交：由 A 推送后另行提供完整 SHA
- B 首轮审查：本地 `b/B-REVIEW-A-UPLOAD-01`，当时未提交远端

本轮不创建 PR，不合并 `main`。请 B 不直接修改 A 分支，只在 B 的独立审查工作树记录复验结果。

## 只需复验的范围

1. 嵌套 Exif/GPS/Interop IFD 中的 MakerNote、设备和镜头序列号必须在发布前拒绝；嵌套目录解析失败同样拒绝；
2. `images/./x.jpg`、`images//x.jpg`、含 `..` 的非规范 ZIP 路径必须在规范化前拒绝；
3. 校验后、rename 前或 rename 后改写 Case、Manifest、图片或目录集合，必须以 `UPLOAD_INTEGRITY_MISMATCH` 拒绝，数据库和正式目录不得形成正常成功结果；
4. SQLite 实际 commit 成功后再抛异常，必须通过独立会话确认 Case 已持久化，保留并复核正式文件，不得形成“有数据库、无图片”；
5. 正式目录回滚删除失败时保留 `rollback_pending`，下一请求可在所有权核验后安全收口并重试；claim 清理失败时 token 仍不得通过 `/dataset` 读取；
6. claim token 被替换或所有权丢失时，不得删除其他事务的正式目录或 claim。

## A 本机门禁

```text
tests/api/test_case_uploads.py + test_upload_transactions.py + test_openapi.py: 34 passed
tests/api: 64 passed
tests: 389 passed
web: 9 passed
Ruff check/format: PASS
mypy: PASS
ESLint: PASS
Vite build: PASS
git diff --check: PASS
```

通过前 `A-UPLOAD-01` 保持 `REVIEW`；B 给出独立 `PASS` 后再由 A 更新为 `DONE`。

## 第二轮整改复验范围（2026-08-11）

- B 第二轮审查：`b/B-REVIEW-A-UPLOAD-01@57f2bb687e114790a87c49eaee7013f135f2be21`
- 首轮 4 个 P1 和 1 个 P2 已由 B 确认关闭，不需要重开；
- 请只复验以下两个新增 P1：

1. claim transition、remove/finalize、rollback 及 rollback debt 恢复在检查后发生所有权切换时，旧事务不能覆盖或删除新 marker，也不能删除新所有者目录；
2. commit 异常后，同 ID 同内容必须确认成功；同 ID 不同内容必须返回 `DATABASE_COMMIT_CONFLICT`，保留其他事务数据库记录，只回滚本事务文件。

A 第二轮本机门禁：上传定向 `38 passed`、API `68 passed`、Python 全仓 `393 passed`、前端 `9 passed`；Ruff、mypy、ESLint、Vite build 和 `git diff --check` 全部通过。
