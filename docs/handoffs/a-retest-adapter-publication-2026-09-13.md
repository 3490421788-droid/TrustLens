# A：Adapter 事务整改复验（ZIP 上传成功）

## 最新结论：A 最终 PASS

A 已在 `a/A-RETEST-B-CHAINS-2026-09-13@5df3372a24193debb0bc6ebd423f4c698d47d4e3` 基于 `34c97b5fc29625f97aa2c071c9683e5d3fa73cd5` 完成最终复验；[报告](../reviews/a-final-retest-b-vision-b-review-transactions-2026-09-13.md)确认两个事务 P1 关闭，B-VISION 更新 DONE，B-REVIEW 仅事务通过、正式开发集/校准/促销误报率仍待完成，保持 DOING。下方“请 A 复验”为历史范围，不再表示事务待审。

LF 规范化为非阻塞备注，后续采用[显式文本/双哈希策略](review-zip-text-policy.md)，不重写现有已通过的 ZIP。

## 上传回执

- 包名：`a_retest_adapter_publication_2026-09-13.zip`
- Google Drive 比赛数据：已上传 ZIP（私有分享链接已移除）
- 冻结分支：`integration/INT-M2-UNIFIED@b22e913a7f9e7dbcaddd3dfe5893fb355a46ec0b`
- SHA-256：`1d260942e67c18c969e4ccf9897e6cea8ad0dd32fc182e92130e9ead7bc4b1cd`
- 本地及 Drive 回读大小：28199 bytes；11 个成员，10 个非 manifest 成员哈希回读一致、CRC 通过。
- 目标目录上传前无同名文件；上传返回 success=true；元数据回读名称、大小、application/zip、父目录 ID 全部一致。未修改共享权限。
- 内容由冻结 Git blob 生成，不打包当前工作树或私有模型/数据/真实产物。

## 请 A 复验

1. B-VISION-01：正式 CLI 不再取得第二份 Artifact claim；同一 token 覆盖 Evidence/runtime/Artifact，失败回滚旧产物并允许重试。
2. B-VISION-01/B-REVIEW-01：晚期所有权切换后旧事务返回所有权错误，新 owner 文件和 token 保留，旧备份不被抢回。
3. 共用事务：验证每目标删除、备份恢复和文件发布前的精确 token 重检，跨目标操作中发生切换时立即停手。

独立 checkout 冻结 SHA 后运行 `python -m pytest tests/unit/adapters -q`、`python -m pytest -q`、`python -m ruff check .`。本包对应 Adapter 152 passed；全仓实跑 618 passed/1 xfailed，最后小修后 Adapter 再跑通过。

请维持正式评论开发集/阈值/促销误报率与真实 IML 资产边界，不将本合同测试视为效果评测，不直接将 B-REVIEW 标为 DONE。INT-DEMO 已 PASS，不重复列入本队列；服务器与延期 P2 不在范围内。

## 上传后继续推进

### CLI 补充 ZIP 上传成功（建议以此包复验）

- 包名：`a_retest_adapter_publication_cli_2026-09-13.zip`
- Google Drive 已上传补充 ZIP（私有分享链接已移除）
- 冻结完整 SHA：`34c97b5fc29625f97aa2c071c9683e5d3fa73cd5`，其包含原整改提交。
- SHA-256：`4e512dd6d0528fb07b464d29a45916e489ffedd7d2c80eda224f5d420ee6e8c1`
- 本地及 Drive 回读：30320 bytes、12 成员；11 非 manifest 成员逐项大小/哈希核验及 CRC 通过。
- 同名检查为空；上传 success=true；回读名称、大小、MIME 与比赛数据父目录一致，未修改共享权限。
- 本包包含原整改源码及新增正式 CLI 合同测试，可一次复验上述两项，不需要将两份包混合覆盖不同基线。

新增正式 IML CLI main + argparse 路径的四场景测试：成功、模型失败、runtime sidecar 生成失败、发布后校验失败；失败时三目标回到旧版本，修正后立即重试成功，证明全程每次调用只有一份联合 claim。backend 为无权重合同替身，不声明真实模型推理。该测试是本包冻结基线之后的增量，以后续远端提交为准，不偷换本包基线。

最新实际验证：全仓 622 passed/1 xfailed；Adapter 专项 156 passed；全仓 Ruff 通过。补充包已上传并完成上述元数据回读。
