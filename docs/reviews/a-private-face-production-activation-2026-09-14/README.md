# A 独立复核：私有人脸 production activation（2026-09-14）

## 裁决

`PASS`，生产受限消费门禁已激活。

A 对精确提交 `integration/INT-M2-UNIFIED@2e2c3a405ac1cee5eb2b00f26412532179f9dcbb` 完成生产字节一致性确认。附件未直接列出完整产品 SHA；A 从远端历史中定位到唯一直接以 proposal 提交 `42f2e5d1472770401a7a750269379fb4b77d1250` 为父、且主题明确为 production activation 的提交，并按该完整 SHA 建立 detached worktree复核，不以 `main` 或分支最新提交替代审查对象。

授权依据为前轮 A proposal 报告 `a/A-REVIEW-PRIVATE-FACE-ACTIVATION-2026-09-14@3c122a35ee07c65970fc5eb50ddf956b9576e360`。

## 精确批准对象

- 生产 registry：1,812 bytes，SHA-256 `e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5`。
- Git blob：`6d27463f5b3cff99c92cd0e8335defa9ebd844ad`，大小 1,812 bytes。
- 编码：UTF-8 无 BOM、纯 LF，0 个 CR；`.gitattributes` 已对该生产路径强制 `eol=lf`。
- 申请 SHA-256：`48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928`。
- 用途决定 `review_sha`：`a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f`，没有错误替换成本轮 proposal 报告 SHA。
- 数据版本：`face_restricted_release_candidate_2026-09-14_v1`。
- 用途：仅 `internal_unlabeled_preparation`。
- 集合：与已批准申请及私有 proposal 中精确有序的 40 Case 完全一致；40 个标识唯一。
- 边界：`consumer_authorized=true`，但 `formal_metric_eligible=false`、`public_redistribution=false`。

生产文件与前轮已下载、已审核的 `proposed_registry.json` 原始字节逐字节一致；代码中的 `APPROVAL_SHA256` 同值。除 production registry 的明确批准列表外，本提交没有把私有申请、图片、ZIP 或候选数据复制进 Git。

## 门禁行为确认

`private_face_consumption_gate.py` 的运行逻辑除批准 SHA 常量外未改变。正式消费仍须同时通过用途、registry 冻结指纹、状态、consumer、版本、request SHA、`review_sha`、精确有序 Case 集合，以及候选数据/回执/成员的重新构建验证；返回值仍为不可变 owned bytes，不返回可变路径。

测试调整没有用生产批准去读取真实私有数据：

- 原 PENDING 拒绝测试改用独立 PENDING fixture，并继续断言拒绝发生在候选读取前；
- owned-bytes 正向测试继续只使用合成 fixture；
- production activation 新测试只读取生产 metadata 和原始字节，不调用 `consume()`；
- 旧 proposal 准备器在生产已批准状态下会在读取申请前拒绝再次准备。

A 未调用真实候选的 `consume()`。独立探针确认 registry 的 status、request SHA、review SHA、用途、版本、Case 顺序、consumer、metric、public 或额外字段任一落盘变化均由冻结指纹拒绝；未知用途在加载 registry/候选前拒绝；重复 proposal 在读取申请前拒绝。

## 自动化门禁

| 验证 | A 本机结果 |
| --- | --- |
| production activation 专项 | `13 passed in 5.60s`，退出码 0 |
| A 独立生产探针 | 1 项正向元数据确认 + 12 项负向边界通过；未调用真实 consume |
| Python 全仓（真实 LFS worktree） | `891 passed, 1 xfailed in 95.59s`，退出码 0 |
| Ruff check | `All checks passed`，退出码 0 |
| Ruff format --check | `5 files already formatted`，退出码 0 |
| 库存总账校验 | 退出码 0 |
| `git diff --check 42f2e5d..2e2c3a4` | 退出码 0 |
| `git lfs fsck 2e2c3a4` | `Git LFS fsck OK`，退出码 0 |

首次全仓在禁用 LFS 展开的 ZIP 导出副本中运行，4 个既有 smoke/offline preset 测试因图片是 LFS 指针而失败，结果为 `887 passed, 4 failed, 1 xfailed`。随后为同一精确 SHA 创建正常还原 LFS 的 detached worktree，确认代表图片为 PNG 原始字节，并从头得到上述 `891 passed, 1 xfailed`；前一结果是审查副本问题，不是产品回归。

## 生效后的使用边界

从本裁决起，B 可以通过冻结门禁对该精确候选执行 `internal_unlabeled_preparation` 受限消费。不得绕开门禁直接读取或复制候选，也不得扩展 Case、用途或版本。

以下事项仍未授权：训练、监督真假标签、正式指标计算、公开分发、正式 Manifest 新增，以及隐私/许可/train split 的任何变更。本轮确认时实际消费仍为 0、训练未启动、正式新增 0、五项正式指标 readiness 保持 blocked。

本报告只进入 A 审核分支；不修改 B 产品代码，不创建 PR，不合并或推送 `main`。本轮未通过项为 0。
