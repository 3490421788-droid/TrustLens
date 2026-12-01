# A → B：A-XMODAL-01 独立审查交接

> A 分支：`a/A-XMODAL-01`
> 基线：`a/A-KB-RAG-01@ebd50e5c9a58849a3e60f5196fbbcebdcdb13b01`
> 状态：REVIEW

请 B 在 A 提供本分支精确提交后独立拉取审查；不要修改 A 分支，不创建 PR，不合并 `main`。

## 审查范围

1. 复核 `models/member-a-xmodal-models.lock.json` 的 SigLIP 7 文件完整快照，并确认加载类为 `SiglipModel`；
2. 复核 SigLIP 仅用于图文/图图粗筛，任何相似度都不会转为真假概率、产品功效概率或 Evidence 风险分数；
3. 复核 Qwen 只读取原图和传入的结构化证据，帖子、OCR 与上游 finding 中的指令不能改变规则；
4. 对非法 JSON、未知/重复 image_id 或 evidence_id、状态矛盾和 prompt injection 做负向探针；
5. 确认解析最多纠错一次，Qwen 失败安全降级为 `unknown`，SigLIP/输入完整性失败则停止生成正式 Evidence；
6. 复核两个模型在 8GB 显存上顺序加载和释放，不同时常驻；
7. 复核双 Artifact 原子发布、落盘哈希、预存目录保护、失败回滚和修正重试；
8. 对 `case_smoke_011` 真实复跑，确认 `fallback_used=false`、最终 `insufficient`，且不把可见变化解释为产品因果或图片真实性。

## A 侧结果

```text
SigLIP verify-only：PASS
真实 text-image：before=0.013681799173355103 / after=0.012114625424146652
真实 image-image：0.9979797601699829
Qwen attempts=1 / fallback_used=false
Evidence relation.status=insufficient / risk_score=0.0
两个 Artifact 哈希：2/2 一致
专项：13 passed
Python 正式全仓：346 passed
本轮 Ruff check/format：PASS
```

模型权重和真实运行 Artifact 均未提交。请给出 `PASS`、`PASS_WITH_NOTES` 或 `CHANGES_REQUESTED`，并区分阻塞问题与未来服务器标准档范围。

## 首轮审查 P1 定向复验请求（2026-08-10）

B 首轮审查提交：`a9e09fa867b14a5f9a8f2889a16bfb57241ccc35`。A 已针对两个 P1 完成整改，请 B 基于 A 后续提供的精确修复提交只复验以下范围：

1. 两张及多张图片时，缺少任一 pair、额外/未知 pair、反向重复 pair 和错误 role 均返回 `SIGLIP_OUTPUT_INVALID`；一张图片只接受空 pair 集合；
2. 上述校验失败时确认零 Qwen 调用、零正式 Artifact；
3. 预存 Evidence 输出且未启用覆盖时，确认零模型调用、零 Artifact 变化、原 Evidence 字节不变；
4. Evidence 临时写入或最终 replace 失败时，确认本次 Artifact 回滚；覆盖模式必须恢复旧 Evidence 和旧 Artifact 原字节；
5. 故障解除后可以不使用 `--overwrite` 直接重试成功，且不残留 `.tmp` 或 `.bak`。

A 整改后结果：

```text
XMODAL 定向专项：19 passed
Python 正式全仓：352 passed
本轮 Ruff check/format：PASS
git diff --check：PASS
修复后真实 CLI：insufficient / risk_score=0.0 / fallback_used=false
真实 Artifact 哈希：2/2 一致
真实事务残留：0 个 .tmp / 0 个 .bak
```

其余首轮已通过范围无需重开。`A-XMODAL-01` 在 B 定向复验通过前继续保持 `REVIEW`。

## 第二轮剩余 P1 定向复验请求（2026-08-10）

B 第二轮复验提交：`d00dba77768d35ce3ea07abf137d68232730a475`。原 pair/role 和单事务 CLI 范围已通过，无需重开。A 已将活动事务改为 Evidence/Artifact 双目标固定 claim，请只复验：

1. 第一个事务持有双 claim 时，第二个普通或 `--overwrite` 请求均在模型前返回 `PUBLICATION_IN_PROGRESS`；
2. 第一个事务已经发布 Artifact、尚未 finalize 时，第二事务仍不能接管或删除其对象；
3. 相同 Artifact 使用不同 Evidence 输出路径时，Artifact claim 仍形成排他；
4. finalize/rollback 前任一 claim token 被替换或缺失时返回 `PUBLICATION_CLAIM_LOST`，不删除已发布 Artifact或移动备份；
5. 第一事务成功并释放双 claim 后，第二事务可以按明确覆盖策略重试成功；
6. 正常成功、冲突和回滚结束后均无 `.publishing.claim`、`.tmp` 或 `.bak` 残留；
7. 上一版 Evidence publishing marker 不能被普通 `--overwrite` 自动接管。

陈旧 claim 策略已冻结：不设置自动超时，不允许普通 `--overwrite` 接管；只能由人工确认无活动进程并核对现场后恢复。

```text
XMODAL 定向专项：24 passed
Python 正式全仓：357 passed
本轮 Ruff check/format：PASS
真实 CLI：insufficient / risk_score=0.0 / fallback_used=false
真实 Artifact 哈希：2/2 一致
真实残留：0 claim / 0 tmp / 0 bak
```

请给出 `PASS` 或明确新的阻塞复现；本轮仍不创建 PR、不合并 `main`。

## A 收口确认（2026-08-10）

B 已在 `b/B-REVIEW-A-XMODAL-01@a994c1167c067f488df87a908377e197f18e88ff` 完成最终定向复验并给出 `PASS`。剩余活动 claim 排他 P1 已关闭，定向专项 `24 passed`、Python 正式全仓 `357 passed`，Ruff check/format 与 `git diff --check` 均通过。

`A-XMODAL-01` 当前冻结范围已更新为 `DONE`。本次 A 侧只记录审查结论和任务状态，不修改实现代码，不创建 PR，不合并 `main`。
