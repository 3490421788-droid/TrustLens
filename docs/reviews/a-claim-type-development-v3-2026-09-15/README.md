# A 定向复验：宣称类型开发冒烟 v3 与盲测隔离（2026-09-15）

## 总体结论

`CHANGES_REQUESTED`。A 对精确提交 `integration/INT-M2-UNIFIED@1fdbbed51165392cf41ec9a215dcba433129c089` 和下载 v3 冻结字节完成独立复验，不以 `main`、分支最新或历史 v2 代替基线。

v3 数据、标签、来源许可和受限用途整改通过；盲测协议设计方向通过，但配套校验器并非失败关闭，六类关键篡改均被错误接受，因此不得宣称盲测门禁已就绪。实际盲测集仍为 `AWAITING_NON_DEVELOPER_BLIND_SET`，本轮没有集合 ID 或哈希承诺可返回。实际训练继续 `NOT_AUTHORIZED`。

## 1. v3 冻结字节、标签与开发集边界

`PASS`，精确绑定 `claim_type_development_pipeline_smoke_60_2026-09-15_v3.jsonl`：94,573 bytes，SHA-256 `3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140`。

- A 从 `/path/to/downloads` 读取用户下载文件，并用被审生成器输出新的不可覆盖文件；两者逐字节一致。
- 60 行、60 个唯一 sample ID、60 个唯一文本 SHA；60/60 文本哈希与整句 Python Unicode `[start,end)` 跨度闭合。
- 五类已统一为 `efficacy / absolute / time_bound / medical / endorsement`；计数为 10/10/10/17/10，7 条 `medical + endorsement`，10 条全零，逐句标签未发现异议。
- 60/60 均为 `development_pipeline_smoke`、`development_partition=development`、`split_proposal=null`、`split_frozen=false`；不再存在 test、可信 validation、阈值选择或泛化主张。
- `approved_labels=null`、`review_status=draft`、`training_authorized=false` 保持诚实。A 本报告批准内容，不自动改写产品数据；B 后续若生成激活文件，必须绑定本报告 SHA 与上述完整数据 SHA。

## 2. 来源、许可与具体用途

来源/许可字段为 `PASS_WITH_RESTRICTIONS`。团队创建、Codex 桌面代理辅助、未复制外部正文、B 承担作者责任且不得自审、项目所有者授权项目数据的记录足以支持本轮狭窄内部用途。执行环境未暴露精确模型 ID，保留 `null` 并记录原因优于猜造，不构成本用途阻塞。

`supervised_claim_type_training_smoke` 的**数据用途层**裁决为 `APPROVED_RESTRICTED`，只允许上述冻结 v3 在独立批准后用于内部监督训练管线冒烟；另允许带明确全合成披露的非指标比赛测试、PPT、视频和现场演示。禁止公开再分发、正式指标、阈值选择、泛化结论及任何未列用途。

该用途批准不等于执行开训。MacBERT 精确 revision、模型资产 SHA 与许可、runner/断点恢复/失败合同、两条获批样本运行冒烟及独立激活绑定尚未关闭，所以**实际训练执行仍 `NOT_AUTHORIZED`，`training_enabled` 必须保持 false**。

## 3. 盲测隔离协议与 P1

角色分离、私有保管、冻结后只释输入、一次评分以及禁止训练/阈值/超参/早停/prompt 修改的协议文本为 `PASS_WITH_NOTES`。A 不创建或接收盲测正文、答案、标签分布或配方；Codex/Git/Drive 开发日志也不适合作为私有答案保管位置。应由真实的非训练成员创建，并由独立审核人私下保管。

`scripts/validate_claim_blind_protocol.py:11-40` 为 `CHANGES_REQUESTED (P1)`：它只检查 request 的五个顶层键、两个布尔值、两个角色和三个禁用用途，随后无条件声明 `blind_material_present=false`。A 的六个负向探针均错误返回 `passed`：

1. `payload.text/payload.labels` 嵌套盲测材料；
2. 顶层 `template_recipe`；
3. 将 input release 改为立即释放；
4. 清空 `required_pre_evaluation_freeze`；
5. 清空 `release_sequence`；
6. 从禁用用途移除 `early_stopping` 与 `prompt_revision`。

最短整改：对 protocol/request 使用精确 schema 或递归拒绝未知字段；校验完整规范标签、状态、最小样本数、角色、冻结字段集合、释放序列、释放条件、私有存储、五项禁用用途，以及所有层级的正文/答案/标签分布/配方别名；返回的 `blind_material_present` 必须由实际检查推导。为以上六类及未知嵌套字段补负向测试。

## 验证结果

| 验证 | A 本机结果 |
| --- | --- |
| v3 原始字节与生成器复建 | 94,573 bytes；SHA 完整一致；逐字节相等 |
| 60 条字段/哈希/标签统计 | 全部通过 |
| B 专项 | `3 passed in 0.09s` |
| A 盲测负向探针 | `0/6` 正确拒绝；六项均误判 `passed` |
| Ruff check / format | 通过；3 files already formatted |
| 库存总账 / 摘要 | 12 records、1,395 units；摘要 current |
| `git diff --check ca2a13a..1fdbbed` | 通过 |
| `git lfs fsck` | `Git LFS fsck OK` |
| Python 全仓（本机） | `859 passed, 35 failed, 1 xfailed`，未复现 B 的 894/1 |

全仓 35 个失败均不在本轮 claim-type diff：2 个 OpenAPI、13 个私有人脸冻结错误码断言、18 个 Windows 文件身份探针、1 个本机缺 `hdbscan`、1 个 schema 导出；本机依赖版本亦未完全达到仓库 CPython 3.11 锁定环境。因此它们记录为当前 A 环境未复现项，不作为本轮 v3 新回归，也不能被写成全仓通过。

本报告只进入 A 审核分支，不修改 B 产品代码、v3 私有文件或盲测材料；不创建 PR，不合并或推送 `main`，不启动训练或计算指标。
