# INT-M2 仓库发布审计（2026-09-12）

## 目标

将发布前依赖人工抄录的 Git 清洁度、远端闭合和公开数据边界改为一个可重复、
失败关闭的机器检查。审计只读仓库和远端引用，不创建 PR、不合并分支、不上传
本地产物。

## 实现

- `src/demo/repository_audit.py`：生成 `repository_release_audit_1.0` 报告。
- `scripts/audit_repository_release.py`：提供直接 CLI、原子 JSON 输出和非零失败码。
- `tests/unit/demo/test_repository_audit.py`：覆盖安全通过，以及脏工作树、错误分支、
  未同步上游和误跟踪 env 的失败关闭边界。
- `tests/test_script_entrypoints.py`：锁定 CLI 可直接执行 `--help`。

门禁检查：

1. 工作树必须干净。
2. 当前分支必须与显式预期值一致。
3. 本地 HEAD 必须与上游跟踪引用一致。
4. 使用 `--verify-remote` 时，必须通过 `git ls-remote` 确认 GitHub 实际 HEAD。
5. Git 不得跟踪 env、数据库、模型权重、私有 intake 或运行 Artifact。
6. 单个受版本控制文件不得超过默认 10 MiB。
7. 赛事清单、运行合同、数据卡、模型清单、执行看板和 Demo 脚本必须已跟踪。
8. 所有受版本控制 Markdown 的仓库内相对链接必须能解析到仓库内现存目标；代码块、
   行内代码、页内锚点和外部 URL 不误报。

## 验证结果

在 `integration/INT-M2-UNIFIED` 上执行远端审计，8/8 项通过：

```text
status: passed
failed_checks: []
head: 7e18277f63ed079c841d0b3048d956a69ab28d39
remote_head: 7e18277f63ed079c841d0b3048d956a69ab28d39
```

本地 JSON 位于 Git 忽略的
`artifacts/int_m2_repository_release_audit_2026-09-12.json`；每次远端 HEAD 更新后
重新生成并把最终哈希写入本地项目记忆。

定向测试结果：

- 新增审计单元测试：`4 passed`
- 新增 CLI 入口测试：`1 passed`
- 新增/变更 Python 文件 Ruff：通过

首轮误用基础 `/path/to/anaconda/python.exe`（Python 3.13.5）时因缺少 FastAPI，
既有 `export_openapi.py` 无法导入；随后定位到项目标准环境
`/path/to/anaconda/envs/trustlens/python.exe`（Python 3.11.15），未安装或修改
用户环境，并在该环境完成最终全量 `572 passed`、全仓 Ruff 通过及本轮关键文件 mypy
通过。首轮解释器错误未计作项目测试结论。
