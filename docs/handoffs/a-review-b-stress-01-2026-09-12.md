# A 复核交接：B-STRESS-01

## 结论

`B-STRESS-01` 的本机压力证据已冻结为独立审计包，状态继续保持 `REVIEW`，等待 A
在不接触服务器的条件下复核。该包只含机器报告、20 份已验证 Run 快照、清单和说明，
不含模型权重、原始 Case、原始评论或图片，不得进入 Git。

## 冻结包

- 文件名：`b_stress_01_review_handoff_2026-09-12.zip`
- 本地私有路径：`/path/to/workspace/private_intake/b_stress_01_review_handoff_2026-09-12.zip`
- ZIP SHA-256：`23c993dc45d8dc1e076ee01de58c73326289491a91e8f3e6a824a1168b46fef3`
- ZIP 大小：`194635` bytes
- 审计证据：27 份；加 `manifest.json` 与 `README.txt` 共 29 个 ZIP 成员
- ZIP CRC、成员集合、逐文件大小与 SHA-256：通过
- 模型权重：0；原始 Case 数据：0；敏感值扫描：通过

该内层 ZIP 已包含在 `a_review_queue_2026-09-12.zip` 中并上传到 Google Drive
“比赛数据”目录，外层文件 ID 为 `1rwkYsg4AhgukYNZiGluvU1Fw1xlwfCYm`，链接为
`（私有分享链接已移除）。
Drive 回读外层大小 `199727` bytes、状态 passed；内层 ZIP 仍以本节 SHA-256 为准。

## A 建议复核范围

先在包含本仓库源码的环境执行：

```powershell
python scripts/audit_stress_review_handoff.py `
  b_stress_01_review_handoff_2026-09-12.zip
```

命令必须返回 `status=passed`、`evidence_file_count=27`、`zip_member_count=29` 和上述
ZIP SHA-256；验证器不落盘解压文件。

1. 用 `manifest.json` 复核全部 27 份证据的大小和 SHA-256；
2. 确认 AIDE before/after 各 20/20，1000 评论 BGE-M3 + HDBSCAN 为 20/20，且三组
   `iterations_failed=0`、输出指纹各为 1；
3. 确认八模块 HTTP 快照为同一配置指纹的 20 个可比 Run，失败率和 fallback 率均为 0；
4. 复算总链 P50/P95 与各模块长尾，确认跨模态是主要长尾；
5. 确认 `evaluation_readiness_20.json` 没有把工程稳定性误报为检测准确率或像素 IoU。

## 本轮门禁

- 交接构建与独立审计专项：`5 passed`
- Python 全仓：`597 passed, 1 xfailed`；唯一 xfail 为明确延期的 P2 Markdown 门禁
- Ruff check：通过
- Ruff format check：通过
- mypy（构建器与审计器）：通过

构建器使用固定输入白名单、冻结副本、确定性 ZIP、最终 ZIP 回读校验和敏感值拒绝，且
缺少任一预期证据时失败关闭。
