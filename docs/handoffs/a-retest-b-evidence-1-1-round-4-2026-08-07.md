# 请 A 第四次复验 B Evidence 1.1 事务修复（2026-08-07）

## 提交边界

- B 分支：`b/B-FACE-01`
- A 第三轮报告：`a/A-REVIEW-B-EVIDENCE-11@e0eb51e`
- B 本轮代码修复：`24b4616 fix(adapter): validate Evidence before artifact publish`
- 当前继续保持 `CHANGES_REQUESTED`，不建立集成分支，不合并 `main`

## 本轮修复

`MediaPipeFaceAdapter.analyze()` 现在按以下顺序执行：

1. 在内存中形成 `alignment.png` 和 `raw_output.json` payload；
2. 从内存 payload 计算期望 SHA-256，并确定 Artifact 相对路径；
3. 执行 `Evidence.model_validate()`；
4. 执行 `validate_evidence_context()`；
5. 只有合同与上下文均通过后才调用 `write_artifact_set()` 发布正式目录；
6. 发布后继续通过 `validate_evidence_artifacts()` 将正式文件与 Evidence 中的内存期望哈希复核。

新增回归覆盖后端第一次返回非法 `evidence_strength`：第一次调用抛出 Pydantic `ValidationError`，不创建正式 Artifact 目录；后端修正后使用同一 Evidence ID 再次调用，可以正常发布两个 Artifact 并通过哈希复核。

## B 本机门禁

- A 专项范围：`98 passed`
- 全仓：`222 passed`
- Ruff format/check：通过
- Mypy `src`：通过，12 个源码文件零问题
- JSON Schema 重导出：与仓库锁定版本无差异
- 完整数据：12 Case、24 图片、12 掩码，0 错误、0 警告

## 建议复验命令

```powershell
git fetch origin b/B-FACE-01
git show --stat 24b4616

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest -q `
  tests/unit/adapters/test_mediapipe_face.py `
  tests/unit/schemas/test_evidence_artifacts.py `
  tests/unit/schemas/test_evidence_transforms.py `
  tests/unit/schemas/test_references.py

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest -q
```

请 A 使用第三轮相同的非法 Evidence 字段故障注入复验：第一次失败后正式目录必须不存在，随后使用相同 Run/Evidence ID 修正字段重试必须成功。在 A 明确通过前，本项不关闭 `CHANGES_REQUESTED`。
