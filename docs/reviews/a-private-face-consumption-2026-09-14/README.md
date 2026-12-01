# A 独立复核：私有人脸消费门禁与具体用途申请（2026-09-14）

## 双重裁决

### 1. 门禁工具

`PASS`。`private_face_consumption_gate.py` 的默认拒绝、冻结 registry、完整申请身份、候选重新验证和 owned-bytes 返回边界通过，本轮工具审核项可更新为 `DONE`。

- 产品冻结基线：`integration/INT-M2-UNIFIED@8eb4b383a51285cf90bb8147b9ee18c656672e05`。
- 后续交接记录：`7846a24fadfc3fd4bdbfa735efc35503eb47cb76`，其父提交为产品冻结基线；该提交不替代被审产品 SHA。
- 前轮候选工具审核：`a/A-REVIEW-PRIVATE-FACE-RELEASE-2026-09-14@639c1c5c94d58b3e527a848327659c2aaa244dd4`，保持 `PASS/DONE`。

### 2. 具体用途申请

`APPROVED_RESTRICTED_CONSUMPTION`。

批准对象严格限定为：

- 申请 SHA-256：`48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928`。
- 数据版本：`face_restricted_release_candidate_2026-09-14_v1`。
- 用途：仅 `internal_unlabeled_preparation`。
- Case 集合：上述申请 JSON 中 `case_policies` 的精确有序 40 个 Case；不能增删、替换或重排。详细集合留在 Google Drive 审核包中，不重复写入 Git。
- 数据边界：40 Case／96 图／31 人物组／179 个 dataset 成员；候选回执 SHA-256 `d65c218e5d57651ca60c0a85e7400156f662e86e300444a4330a09c5f8aaa466`。
- 返回边界：只允许按选定 Case 返回标准 Case、其引用图片和 governance 的当次不可变 bytes；不得返回可变路径或 `source_cases` 原始 JSON。

禁止范围不变：不启动训练，不作为 normal/tampered 监督真值，不用于正式指标，不公开再分发，不扩大许可，不修改正式 Manifest。全部 Case 保持 `indeterminate/weak`、train 冻结、`formal_new_cases=0`、`formal_metric_eligible=false`、`public_redistribution=false`。

这是用途决定，不等于当前生产配置已激活。产品冻结提交中的 registry 仍为 `PENDING_INDEPENDENT_ADMISSION_REVIEW`、空 Case 集合、`consumer_authorized=false`，因此当前生产调用仍必须拒绝。B 后续只能用本报告最终 A 提交 SHA 作为 `review_sha`，把上述精确 request SHA、版本、用途和有序 Case 集合写入单独 activation 提交并冻结新的 registry 指纹；该 activation SHA 仍需 A 定向核对。在 activation 通过前，不得声称已授权消费。

## 下载包与申请重建

- ZIP：`a_private_face_consumption_2026-09-14_v1.zip`。
- A 实测：12,373 bytes，SHA-256 `e160bf8cd8ab23433c30816e0ce7ae9183d6a3083194b5652990cd7d1d17aa73`。
- 精确 3 个成员：申请 JSON、README、外层 receipt；CRC、外层 receipt 的两项大小/SHA、重复、加密、链接和危险路径检查通过。
- 申请 JSON：69,571 bytes，SHA-256 `48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928`。

A 使用前轮已复核真实候选根重新生成申请，结果与 ZIP 中申请 JSON 逐字节一致：

```text
case_policy_count=40
unique_case_ids=40
person_group_count=31
file_count=179
internal_unlabeled_allowed_count=40
all_train_frozen=true
all_weak_indeterminate=true
all_non_metric_nonformal=true
request_bundle_equal=true
```

五个带附加 split 批准限制的 Case 原限制全部保留。本用途是内部无标签材料准备，未越过这些 Case 的 `internal_training_unlabeled_after_split_freeze`、隐私派生、非正式指标及不得作为真假真值边界；具体 Case 标识以申请 SHA 锁定的 Drive JSON 为准。

## 门禁实现核验

生产 registry 的规范化 SHA-256 实测为 `49e65622991add53b0d5f2a82048d9657503d4b34297bac0f53d724d0d40b13e`，与代码冻结常量一致。当前状态：

```json
{
  "status": "PENDING_INDEPENDENT_ADMISSION_REVIEW",
  "purpose": "internal_unlabeled_preparation",
  "case_ids": [],
  "review_sha": null,
  "request_sha256": null,
  "consumer_authorized": false,
  "formal_metric_eligible": false,
  "public_redistribution": false
}
```

`consume()` 先核对 purpose 和冻结 registry；生产未批准时不会调用 `build_request()`，因此不会先读取私有候选再拒绝。批准后仍会重新执行候选 dataset、wrapper、冻结 Case/图片锚点、完整 receipt 与申请重建，仅在用途、review SHA、版本、有序 Case 集合和申请 SHA 全部闭合后返回 `MappingProxyType[str, bytes]`。

## A 独立负向探针

A 自建 20 项拒绝场景均未出现意外放行：

- 生产 PENDING 的有效 purpose：`INDEPENDENT_ADMISSION_REQUIRED`，且注入的私有数据读取哨兵未触发。
- 未知 purpose：`CONSUMPTION_PURPOSE_DENIED`，在读取候选前拒绝。
- 对生产 registry 的 status、consumer、review SHA、request SHA、Case 集合、purpose、version、metric、public 任一落盘修改：均为 `ADMISSION_APPROVAL_NOT_FROZEN`。
- 受控测试批准后，未知 Case 为 `CASE_NOT_ADMITTED`；申请 SHA 或 Case 集合变化为 `ADMISSION_REQUEST_IDENTITY_CHANGED`；版本变化由 `RELEASE_FINAL_RECEIPT_CHANGED` 拒绝。
- candidate receipt、标准 Case、图片、额外成员分别由 `RELEASE_FINAL_RECEIPT_CHANGED`、`FROZEN_CANONICAL_CASE_MISMATCH`、`FROZEN_IMAGE_HASH_MISMATCH`、`DATASET_EXACT_MEMBER_SET_MISMATCH` 拒绝。
- validator snapshot 返回后动态修改 Manifest，由 `RELEASE_FINAL_MEMBER_CHANGED` 拒绝。

唯一允许路径仅在受控测试中注入精确批准对象：返回 3 个成员，全部为不可变 bytes，映射不可赋值，不含 `source_cases`。该 mock 只证明批准后的代码路径，不代表生产 registry 已批准。

## 自动化门禁与环境说明

| 验证 | A 本机结果 |
| --- | --- |
| 消费门禁专项 | `6 passed in 6.39s`，退出码 0 |
| Python 全仓（短 basetemp） | `884 passed, 1 xfailed in 120.36s`，退出码 0 |
| Ruff check | `All checks passed`，退出码 0 |
| Ruff format --check | `2 files already formatted`，退出码 0 |
| `git diff --check 03693df..8eb4b383` | 退出码 0 |
| `git lfs fsck 8eb4b383` | `Git LFS fsck OK`，退出码 0 |

第一次全仓使用过长的 D 盘 basetemp，两个既有上传事务测试分别残留目录，结果为 `882 passed, 2 failed, 1 xfailed`；继续加长路径单独复跑时，失败提前为 `.trustlens-upload-claims/.../publishing.<64hex>.json` 创建 `FileNotFoundError`。改用短路径 `/path/to/worktree*` 后两项立即 `2 passed`，全仓从头复跑得到上述 884/1，确认是 Windows 路径长度环境伪失败，不是本轮产品回归。

冻结提交差异中没有图片、ZIP、用途申请 JSON、模型或其他私有载荷进入 Git/Git LFS。本轮 `PYTHONUTF8=1` 输出无 warning。

## 交付边界

- 本报告只进入 A 审核分支，不修改 B 产品代码或生产 registry。
- 私有图片、候选目录、申请 JSON、ZIP、运行缓存和真实 Artifact 不进入 Git/Git LFS。
- 不创建 PR，不合并或推送 `main`，不启动训练。
- 工具 `PASS` 与具体用途 `APPROVED_RESTRICTED_CONSUMPTION` 是两个独立裁决；生产 activation 尚未完成。
