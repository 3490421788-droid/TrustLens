# A 独立复核：私有人脸 activation proposal（2026-09-14）

## 裁决

`PASS`。

A 对精确提交 `integration/INT-M2-UNIFIED@42f2e5d1472770401a7a750269379fb4b77d1250` 的 activation proposal 完成独立复核。该提交的父提交为交接记录 `7846a24fadfc3fd4bdbfa735efc35503eb47cb76`；本裁决不以 `main` 或分支最新提交代替被审 SHA。

批准对象严格限定为：

- 申请 SHA-256：`48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928`。
- 前轮 A 用途决定：`a/A-REVIEW-PRIVATE-FACE-CONSUMPTION-2026-09-14@a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f`。
- 数据版本：`face_restricted_release_candidate_2026-09-14_v1`。
- 用途：仅 `internal_unlabeled_preparation`。
- 集合：申请中精确有序的 40 Case／96 图／31 人物组；具体标识留在私有审核包中，不写入 Git。
- 待激活 registry：1,812 bytes，SHA-256 `e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5`。

这项 `PASS` 允许 B 在单独生产 activation 提交中把上述 registry **逐字节原样**移动到生产位置，并同步更新代码冻结指纹。不得增删、替换、重排 Case，不得改变用途、版本、申请 SHA、前轮 `review_sha`、正式指标或公开分发边界。生产 activation 提交完成后，应在首次消费前核对生产文件与本报告批准 SHA 逐字节一致、代码常量一致且门禁回归通过；若任一字节或范围变化，本批准失效并须重新复核。

## 当前状态边界

被审提交只生成仓库外 proposal，没有修改生产 registry：

```text
proposal_status=PENDING_ACTIVATION_RECHECK
production_registry_changed=false
production_status=PENDING_INDEPENDENT_ADMISSION_REVIEW
production_consumer_authorized=false
actual_consumption_performed=false
training_started=false
formal_new_cases=0
formal_metric_eligible=false
public_redistribution=false
```

因此 `42f2e5d` 本身仍不构成生产消费授权。正式 activation 落盘并完成上述一致性确认前，不得消费、训练、计算正式指标或公开分发。隐私、许可事实与 train split 本轮不重审。

## 下载包与独立重建

- ZIP：`a_private_face_activation_2026-09-14_v1.zip`。
- A 实测：3,177 bytes，SHA-256 `c0f7d08c3b3994667316360c13a443548e9f16fa222e2dc75b9827df50b1fe68`。
- 精确 4 个成员；CRC、重复、危险路径、链接和加密检查通过。
- activation receipt：810 bytes，SHA-256 `350a65cd64a05dd8d74da0bc1afa9e197d26330e73989e0b774e769193a75f2b`。

A 使用前轮独立重建且已批准的 request JSON 运行被审脚本，得到的 `proposed_registry.json` 与 `activation_receipt.json` 均和下载包逐字节一致。提案完整绑定申请 SHA、前轮 A `review_sha`、用途、版本、40 个唯一且有序的 Case，以及 40／96／31 统计。

## 实现与负向边界

`prepare_private_face_activation.py` 只读取冻结申请和当前生产 registry，不导入或调用消费入口。它拒绝已存在输出、Git 内输出、非批准申请字节、批准范围变化、运行中生产 registry 变化、输出成员扩张及成功前后字节/身份变化。

A 自建 9 项负向探针全部按预期拒绝：

- 未批准的申请字节、用途变化和 Case 顺序变化；
- 已存在输出与 Git 仓库内输出；
- 运行中生产状态变化；
- proposal 成员被改写、额外成员注入及最终快照后 receipt 被改写。

没有出现意外放行。代码中的 Case 唯一性检查在精确 `case_policies == expected_plan()["cases"]` 之后仍作为纵深校验保留。

## 自动化门禁

| 验证 | A 本机结果 |
| --- | --- |
| activation + consumption 专项 | `12 passed in 5.43s`，退出码 0 |
| A 独立负向探针 | `9 independent negative probes passed`，退出码 0 |
| Python 全仓（短 basetemp） | `890 passed, 1 xfailed in 130.15s`，退出码 0 |
| Ruff check | `All checks passed`，退出码 0 |
| Ruff format --check | `4 files already formatted`，退出码 0 |
| `git diff --check 7846a24..42f2e5d` | 退出码 0 |
| `git lfs fsck 42f2e5d` | `Git LFS fsck OK`，退出码 0 |

首次在工作区内部使用 pytest basetemp 时受 Windows ACL 影响，出现临时目录创建/遍历错误；改用短路径 `/path/to/worktree*` 后专项及全仓均从头通过，确认是执行环境伪失败，不是产品回归。

## 交付边界

- 本报告只进入 A 审核分支，不修改 B 产品代码或生产 registry。
- 私有图片、候选目录、申请 JSON、proposal JSON、ZIP、运行缓存和真实 Artifact 不进入 Git/Git LFS。
- 不创建 PR，不合并或推送 `main`，不启动训练或消费。
- 本轮未通过项为 0。
