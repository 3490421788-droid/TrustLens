# A 最终定向复验 B-VISION-01 / B-REVIEW-01 事务整改（2026-09-13）

- 冻结基线：`integration/INT-M2-UNIFIED@34c97b5fc29625f97aa2c071c9683e5d3fa73cd5`
- 原整改提交：`b22e913a7f9e7dbcaddd3dfe5893fb355a46ec0b`
- B-VISION-01 事务结论：`PASS`
- B-REVIEW-01 事务结论：`PASS`

## 审核包

| 文件 | 大小 | SHA-256 | 结果 |
|---|---:|---|---|
| `a_retest_adapter_publication_2026-09-13.zip` | 28199 | `1d260942e67c18c969e4ccf9897e6cea8ad0dd32fc182e92130e9ead7bc4b1cd` | 11 个成员及 Manifest 通过 |
| `a_retest_adapter_publication_cli_2026-09-13.zip` | 30320 | `4e512dd6d0528fb07b464d29a45916e489ffedd7d2c80eda224f5d420ee6e8c1` | 12 个成员及 Manifest 通过 |

两个包均无重复成员、绝对路径或路径穿越，Manifest 登记集合、大小和逐文件 SHA-256 全部闭合。最新包内 10 个仓库载荷与 `34c97b5` 在 LF 规范化后内容完全一致；Git blob 为 CRLF、包载荷为 LF，包专用 `README.md` 不对应仓库根 README。该差异不影响代码语义和本轮事务结论，但后续构建器应明确记录换行规范化策略，不能再表述为逐字节 Git blob 复制。

## 两项 P1 复验

1. 正式 IML CLI 只取得一份覆盖 Evidence、runtime 与 Artifact 的联合 claim，并把同一 claim 传入 Adapter；Adapter 不再对相同 Artifact 目录重复 claim。
2. 正常成功、模型失败、runtime sidecar 失败、发布后 Artifact 校验失败均走正式 `main()` 与 argparse 路径；失败后三目标恢复旧版本，修正后可原路径重试，无 marker、backup 或 staging 残留。
3. IML 与评论取证在验证失败清理窗口发生 owner 切换时返回 `ARTIFACT_CLAIM_LOST`，新 owner 的目录、文件及 marker 保留。
4. 共用多目标事务在单目标删除前及目标之间重新核对精确 token；owner 切换后立即停止，不恢复旧备份覆盖新 owner。

## 门禁

- 原 P1 精确场景：`10 passed`。
- Adapter 专项：`156 passed`。
- Python 全仓：`622 passed, 1 xfailed`。
- `git lfs fsck`：通过。
- 全仓 `ruff check .`：通过；涉及的 7 个文件 `ruff format --check`：通过。

首次全仓运行使用深层工作树内 basetemp，上传 claim marker 超过 Windows 路径长度而出现环境性失败；改用 D 盘仓库根下全新短 basetemp 后全仓通过。该现象与整改代码无关，不记为回归。

## 状态与边界

- `B-VISION-01`：此前输入哈希、模型身份、预处理、Evidence/Artifact、真实 Run 掩码统计和未校准语义均已通过；本轮最后两个事务 P1 已关闭，可由 `REVIEW` 更新为 `DONE`。
- `B-REVIEW-01`：本轮事务 P1 已关闭，但正式评论开发集、阈值校准和正常促销误报率仍未完成，继续保持 `DOING`，不得更新为 `DONE`。
- A 机仍未持有冻结 IML-ViT 源码和 checkpoint，本轮没有重新声明跨机真实 IML 推理；此前已核验的真实 Run 产物范围未重开。
- 未修改 B 或 integration 分支，未创建 PR，未合并 `main`。
