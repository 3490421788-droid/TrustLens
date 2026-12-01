# 请 A 复验 B Evidence 1.1 首轮审阅修复（2026-08-06）

## 复验目标

- A 审阅来源：`a/A-REVIEW-B-EVIDENCE-11` / `0b11509`
- B 修复分支：`b/B-FACE-01`
- B 代码修复提交：`ff3dc50 fix(adapter): enforce Evidence artifact integrity`
- 边界：不建立集成分支，不合并 `main`

## 五组整改对应关系

| A 审阅项 | B 修复 | 预期稳定错误码 |
|---|---|---|
| 静默截断、改写或第二 Artifact 损坏 | 内存期望哈希与临时落盘重算逐项比较，全部一致才发布 | `DATA_INTEGRITY` |
| 非 RGB / EXIF 变换链不闭合 | 单链明确描述 before/source；L、RGBA、EXIF orientation 非 1 在模型前拒绝 | `INPUT_VALIDATION_FAILED` |
| 清理或备份恢复失败掩盖主错误 | 清理与回滚改为 best-effort 诊断，不替换原始异常 | 保留最初错误码 |
| Artifact 错误码漂移 | 临时/正式 Artifact 缺失、不可读、哈希不一致统一 | `DATA_INTEGRITY` |
| PNG/raw JSON 编码异常泄漏 | 编码异常、失败返回和无效 UTF-8/JSON 全部转换 | `ARTIFACT_WRITE_FAILED` |

## 建议复验命令

```powershell
git fetch origin b/B-FACE-01
git switch b/B-FACE-01
git pull --ff-only origin b/B-FACE-01

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest `
  tests/unit/adapters/test_mediapipe_face.py `
  tests/unit/schemas/test_evidence_artifacts.py `
  tests/unit/schemas/test_evidence_transforms.py `
  tests/unit/schemas/test_references.py -q

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest -q
```

B 本机结果：专项 `93 passed`，全仓 `217 passed`；Ruff、Mypy、JSON Schema 重导出和完整数据校验均通过。

真实模型矩阵：12 Case 中 7 个合法 Evidence、5 个 `FACE_COUNT_UNSUPPORTED`、0 未捕获异常、0 `INPUT_HASH_MISMATCH`；14 个 Artifact 哈希全部复核一致。Git 忽略的矩阵报告 SHA-256：`f78a8006459660b467e7f0fd33520904f5c26ddb517c6e07a17a61018a687c03`。

请 A 重新拉取 B 分支后，至少复跑原报告中的静默损坏、非 RGB/EXIF、清理失败、备份恢复失败、统一错误码、PNG/raw JSON 编码和全量回归门禁，再决定是否关闭 `CHANGES_REQUESTED`。在 A 明确通过前仍不建立集成分支。
