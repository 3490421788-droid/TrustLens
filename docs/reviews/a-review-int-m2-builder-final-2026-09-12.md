# A 复验 INT-M2 通用真实 Run 交接构建器

- 被审基线：`integration/INT-M2-UNIFIED@dd255fe4ea7dc9545e690ab467dad056cd10a3a3`
- 远端现状复核：`integration/INT-M2-UNIFIED@6b1c39de45583af64b5c4eecade0d2e837451efb`
- 结论：`PASS`
- P1/P2：本轮范围内无新增问题；双方明确延期的 Markdown 链接门禁不在本轮。

## 独立复验结果

1. Artifact 白名单只允许四类 kind 与匹配的 JSON/PNG/JPEG/WebP/SVG MIME；`.task`、`.tflite`、`.pt`、`.pth`、`.ckpt`、`.onnx`、`.safetensors`、`.gguf`、`.pb` 均在复制前拒绝。
2. snapshot 只读取一次并写入冻结目录；Artifact 复制到冻结目录后立即按 snapshot SHA-256 校验。
3. 打包前、临时 ZIP、原子发布后的最终 ZIP 均复核成员集合、重复项、CRC、Manifest、README、snapshot 和 Artifact 大小/SHA-256。
4. 模型误装、源复制竞态和冻结副本打包前改写均失败关闭，不留下本次目录或 ZIP。
5. 已下载真实 Run 包仍为 17 个成员、14 个 Artifact，ZIP SHA-256 为 `e106981eaedfd1edbfab25ed557c7d52abe8c981aeb1b058f0c0039527289c8a`；原包不需要重建或重传。

## 实测门禁

```powershell
python -m pytest tests/unit/demo/test_int_m2_run_handoff.py tests/unit/demo/test_a_int_m2_review_probes.py -q --basetemp .pytest-int-m2-builder
python -m pytest tests -q --basetemp .pytest-a-queue-full-2
python scripts/audit_repository_release.py --expected-branch integration/INT-M2-UNIFIED --verify-remote
```

- 构建器与原 A 探针：`6 passed, 1 xfailed`；xfail 为延期 P2。
- 最新集成全仓：`597 passed, 1 xfailed`。
- 最新远端发布审计：`8/8 passed`，本地、upstream 与远端 SHA 均为 `6b1c39d...`。
- Ruff lint、构建器 mypy：通过。

本结论只关闭通用交接构建器的两项 P1，不替代真实模型效果或 UI 彩排结论。未创建 PR，未合并 `main`。
