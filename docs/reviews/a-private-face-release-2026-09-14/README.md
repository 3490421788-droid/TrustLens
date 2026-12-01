# A 独立复核：私有人脸受控落库候选工具（2026-09-14）

## 裁决

`PASS`。新复制与 `--verify-only` 工具审核通过，本轮工具审核项可更新为 `DONE`。

- 产品冻结基线：`integration/INT-M2-UNIFIED@bb36fcf7d7ee42491c57c124367726eac4932ec4`。
- 后续交接记录：`78b25f5fd9bd065078ab5eebc85e91c1400756ec`，其父提交为产品冻结基线；该提交不替代被审产品 SHA。
- 前轮合同审核：`a/A-REVIEW-FACE-DATASET-CONTRACT-2026-09-14@8a4c4f07c36b008f09974f0cb263414c8439fbe9`，保持 `PASS/DONE`。
- 本轮范围：`prepare_private_face_release.py` 的 owned-bytes 复制、仓库外新目标、候选回执、精确 wrapper 与独立 verify。
- 不重审：已批准图片隐私、许可事实和 train split；无需补图。

本结论只批准新工具的复制和复核合同，不是数据正式准入。候选继续保持 `private_release_candidate_pending_tool_review`、`indeterminate/weak`、train 冻结、`consumer_authorized=false`、`formal_new_cases=0`、`formal_metric_eligible=false`、`training_started=false`；不授权任何成功返回后的可变路径直接消费。

## 下载包完整性

- ZIP：`a_private_face_release_candidate_2026-09-14_v1.zip`。
- A 实测大小：10,371 bytes。
- A 实测 SHA-256：`86f60e51348021614ab761e2d1a29ff0bb4e2ecb0106a9154eb2961345f4ecd8`。
- 精确 3 个成员：`payload/receipt/candidate_receipt.json`、`payload/guide/README.md`、`receipt.json`。
- CRC、外层 receipt 的两项大小/SHA、精确成员集合、重复、加密、符号链接和危险路径检查均通过。
- ZIP 不含图片、源 Case 原文、模型或训练产物；candidate receipt 只保存冻结相对路径、大小、SHA 与受限状态。

检查期间 PowerShell 界面曾把 README 中文显示成乱码；A 随后直接检查 UTF-8 严格解码和 Unicode 码点，确认文件中的中文码点正确，异常仅为命令输出链编码伪影，不计为包缺陷。

## 真实 40/96/31 正向复制

A 复用前轮已独立重建并通过合同门禁的 179 文件 prepared 根，在仓库外新目录调用冻结产品工具：

```text
prepare_exit=0
verify_only_exit=0
case_count=40
image_count=96
person_group_count=31
source_file_count=179
candidate_dataset_file_count=179
candidate_wrapper_file_count=180
source_equals_candidate=true
receipt_equals_source=true
wrapper_top_level=candidate_receipt.json,dataset
```

新生成的 `candidate_receipt.json` 为 33,544 bytes，SHA-256 `d65c218e5d57651ca60c0a85e7400156f662e86e300444a4330a09c5f8aaa466`，与下载 ZIP 内回执逐字节一致。prepared 源、候选 dataset 与回执列出的 179 项路径/大小/SHA 三方完全相等；原 prepared 根和批准原图未被覆盖。

回执保持以下边界：

```json
{
  "status": "private_release_candidate_pending_tool_review",
  "label": "indeterminate",
  "label_strength": "weak",
  "split": "train",
  "requires_governance_sidecar": true,
  "consumer_authorized": false,
  "formal_new_cases": 0,
  "formal_metric_eligible": false,
  "training_started": false
}
```

## 独立负向验证

A 没有用 B 的成功结果代替本机验证。除复跑 B 新增 14 项回归外，另行构造 31 个拒绝场景，未出现意外放行：

- 完整回执字段：schema、version、status、两合同 SHA、review scope、三项计数、label、strength、split、governance 要求、formal new、metric、training、consumer 和 files 共 18 项任意扩张或改写，全部由 `RELEASE_FINAL_RECEIPT_CHANGED` 拒绝。
- wrapper 集合：额外文件、额外空目录由 `DATASET_EXACT_MEMBER_SET_MISMATCH` 拒绝；缺失 candidate receipt、缺失 dataset 成员由 `DATASET_MISSING_MEMBER` 拒绝。
- 链接边界：真实 hardlink 由 `DATASET_HARDLINK_REJECTED` 拒绝；真实 junction/reparse 由 `DATASET_LINK_REJECTED` 拒绝。特殊文件及其余链接边界由冻结 snapshot 回归覆盖。
- 目标与版本：已有目标不覆盖，源/目标重叠、仓库内目标和危险版本均拒绝。
- 动态边界：源 Case、图片、Manifest、governance、dataset receipt 在复制期间修改均拒绝且不产生完成回执；目标在回执前修改由 `DATASET_IDENTITY_CHANGED` 拒绝。
- 失败恢复：故意在完成回执写入后破坏 dataset，prepare 返回 `RELEASE_FINAL_MEMBER_CHANGED`；即使失败目录已有 receipt，再执行 verify 仍由 `PREPARED_RECEIPT_HASH_MISMATCH` 拒绝，证明不能按 receipt 存在放行。

工具按本次 validator 返回的 `DatasetSnapshot.payloads` 写入目标；复制后的 dataset、最终 wrapper 和源 snapshot 在成功前均做精确集合与最终身份/字节复核。verify 不信任候选内自报授权，而是从冻结合同和实际 dataset 独立重建完整预期回执后逐字节比较。

## 自动化门禁

| 验证 | A 本机结果 |
| --- | --- |
| 新工具专项 | `14 passed in 26.35s`，退出码 0 |
| Python 全仓 | `878 passed, 1 xfailed in 121.41s`，退出码 0 |
| Ruff check | `All checks passed`，退出码 0 |
| Ruff format --check | `2 files already formatted`，退出码 0 |
| `git diff --check be5de59..bb36fcf` | 退出码 0 |
| `git lfs fsck bb36fcf` | `Git LFS fsck OK`，退出码 0 |

A 在 `PYTHONUTF8=1` 下运行全仓，本轮没有 warning。代码差异没有图片、ZIP、candidate receipt、模型或其他私有二进制进入 Git/Git LFS。

## 交付边界

- 本报告只进入 A 审核分支，不修改 B 产品代码。
- 私有图片、候选目录、ZIP、运行缓存和真实 Artifact 不进入 Git/Git LFS。
- 不创建 PR，不合并或推送 `main`，不启动训练。
- 后续若要让 CaseRepository、训练或评测消费候选，必须另设准入/消费门禁，并在消费时重新 verify 或直接消费当次 owned bytes；本次 PASS 不授权历史成功后的可变路径。
