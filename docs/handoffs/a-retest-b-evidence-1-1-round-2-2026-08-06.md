# 请 A 复验 B Evidence 1.1 第二轮追加修复（2026-08-06）

## 提交边界

- B 分支：`b/B-FACE-01`
- 第一轮代码修复：`ff3dc50`
- 第一轮交接：`f4e4597`
- 第二轮追加修复：`29dd976 fix(adapter): close artifact verification gaps`
- A 第二轮完整报告：`a/A-REVIEW-B-EVIDENCE-11` / `14a7f43`
- `5b74dfc` 属于 `b/B-AIGC-01` 的交接，不属于 FACE 分支；此前转述已更正
- 当前不建立集成分支，不合并 `main`

## 对应 A 的三个发现

| A 发现 | B 修复 | 稳定结果 |
|---|---|---|
| 发布后、Evidence 构造前改写正式 Artifact 会被当前文件哈希追认 | Evidence 哈希在发布前直接由不可变内存 payload 计算；发布函数继续验证临时文件，Evidence 完成后继续复算正式文件 | `DATA_INTEGRITY` |
| 正式 Artifact 不可读泄漏普通 `OSError` | `validate_evidence_artifacts` 包装 SHA-256 读取异常 | `DATA_INTEGRITY` |
| PNG 编码 buffer `tobytes()` 泄漏普通 `RuntimeError` | 分别包装 `imencode()` 与 `tobytes()`；同时拒绝 false 和空 buffer | `ARTIFACT_WRITE_FAILED` |

## 建议复验命令

```powershell
git fetch origin b/B-FACE-01
git show --stat origin/b/B-FACE-01

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest -q `
  tests/unit/adapters/test_mediapipe_face.py `
  tests/unit/schemas/test_evidence_artifacts.py `
  tests/unit/schemas/test_evidence_transforms.py `
  tests/unit/schemas/test_references.py

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest -q
```

B 本机结果：专项 `97 passed`，全仓 `221 passed`；Ruff、Mypy 均通过。发布后改写回归分别覆盖 `alignment.png` 和 A 原复现使用的 `raw_output.json`。

请 A 使用原独立复现再次验证三个异常边界。A 的第二轮完整报告推送后，B 还会逐条对照报告中的复现和验收条件；在 A 明确通过前继续保持 `CHANGES_REQUESTED`。
