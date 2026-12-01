# main 统一与历史归档（2026-10-11）

`main` 是唯一权威产品主干。当前有效实现继承终审集成 `ee713d5f68a0f1f8ff44737fe0b168fa26b1afa6`，保留数据端点安全修复、Agent/UI、独立数据工具、受限 Claim60 运行依赖及 CI。原 `main@98effd279e3eaacb1be344434e4f5a1f2dd49b81` 是其祖先（0 个 main 独有提交、集成领先 94 个），采用正常快进，无强推、无整树 ours/theirs、无重新激活被 revert 的训练历史。

## 分支与归档

本次远端分支已从 327 个收口为 **1 个：`main`**，326 个旧名称已逐项读回确认不存在，没有并发 SHA 或保护例外。337 个归档标签完整 SHA 全部匹配。没有发现必须依赖远端分支名称的现行执行入口或开放 PR。现有本地分支仍供恢复未提交成果使用；7 个原脏工作树状态、21 个文件哈希及另外 89 个工作树的 HEAD/分支保持不变。见[清理与保护核验](cleanup-verification.json)。

共执行 10 批条件删除，其中 3 批因 TLS 失败未删成，保留非零原始回执，重新读取远端并重验全部门槛后才继续。其余 7 批删除成功；不把失败批次写成通过。

[branch-map.csv](branch-map.csv) 保存 337 个历史名称、完整提交 SHA 和归档标签，包括上一轮已清理的 10 个名称。标签命名 `archive/2026-10-11-before-main/<旧分支名>`；它们是历史快照，不是正在开发的分支。标签固定在原 SHA，不覆盖、不移动。新工作应从 `origin/main` 创建有具体任务的短期分支，完成后合回 main。

归档包含原来的审核/交接、冻结合同、失败整合、实验和曾被工作树占用的远端分支。它们不被删除历史、不自动获得产品准入。此前 [40 个独有分支的取舍](../../reviews/final-local-review-20261011/unique-branch-decisions.csv)继续适用：B-EXP 通用执行器未纳入当前 Agent 路线；旧 CPU S2/S3/Q/U、数据准入和训练合同留作独立历史；Claim60 242 文件全树试合并的 63 项失败及 revert 保留。现有有效代码已有全量回归，不为追求单主干而重引不兼容实验。

## 备份与恢复验证

刷新前的两次远端 mirror 尝试分别遭 TLS 失败和长时间无进展，保留失败目录。随后从已成功 fetch 的本地副本通过独立 Git 传输复制对象，引用身份来自本轮实时 `git ls-remote origin`。目标 bare 仓库没有 alternates/共享对象存储；对全部远端引用和 SHA 逐项比较后创建完整 bundle，再从 bundle 独立 mirror 克隆并 `git fsck --full`。实际结果见 [backup-proof.json](backup-proof.json)。旧备份不覆盖。

本地备份目录在交付回执中登记；bundle 不上传到 Git，也不包含 LFS 载荷、未提交文件或私有模型/数据。它们的原位置均保留。全部 337 个归档标签需推送并读回验证完整 SHA 后，才允许删除分支。删除仅对冻结快照中的每个预期旧 SHA 作 compare-and-delete；任何 SHA 漂移、未确认保护状态或异常保留为阻塞，不强行覆盖。

### 从远端归档查看或恢复

在干净的专用检出使用下列命令；将标签、SHA 和新目录替换为清单中的实际值。不要在有未提交成果的旧工作树强制切换。

```powershell
git fetch origin --tags
git rev-parse 'refs/tags/archive/2026-10-11-before-main/codex/server-dataset-tools-2026-10-09^{commit}'
# 结果必须与 branch-map.csv 中完整 archived_sha 一致。
git worktree add --detach <NEW_RESTORE_DIRECTORY> refs/tags/archive/2026-10-11-before-main/codex/server-dataset-tools-2026-10-09
```

恢复远端开发分支不是日常步骤。若以后明确需要，先确认同名分支不存在，再以清单中的 SHA 普通创建新恢复分支；禁止覆盖别人后来创建的同名分支：

```powershell
git ls-remote --heads origin refs/heads/recovery/<NEW_TASK_NAME>
git push origin <ARCHIVED_FULL_SHA>:refs/heads/recovery/<NEW_TASK_NAME>
```

若远端不可用：

```powershell
git clone --mirror <BACKUP_ROOT>/repository.bundle <NEW_RESTORE_ROOT>/repository.git
git -C <NEW_RESTORE_ROOT>/repository.git fsck --full
git clone <NEW_RESTORE_ROOT>/repository.git <NEW_WORKING_COPY>
```

## 冻结依赖与历史说明

`scripts/claim60_launch/prepare.py` 的 `PublicGit.read` 使用完整 SHA 和 `git --no-lazy-fetch show`；`scripts/claim_type_60_label_use_core_v1.py` 同样按固定 SHA 读取。CI 使用完整历史 checkout，并在清理后对 main 精确 SHA 再跑全量测试。不能用只复制当前源码的 ZIP 代替这些 Git 对象。

当前代码/配置中的 4 处分支名称引用位于 `configs/data/material_review_ledger_v1.json`（3处）及 `scripts/prepare_face_reaudit_closure_delta.py`（1处），均为带完整 SHA 的历史审核元数据，没有按名字读取远端分支。保持这些原字节；用本清单将历史名解析为归档标签/完整 SHA，不偷改冻结合同。当前仓库 Markdown 没有指向待删分支名的 GitHub blob/tree 链接；已有固定 SHA 链接继续可由归档标签保留对象。

历史文件中的 `git ls-remote --heads <旧分支>` 是当时交接验证步骤，不表示旧分支仍活跃。复验历史时用标签 SHA 与清单比对；若要重现旧合同要求的本地 branch 名，可在新的隔离恢复目录创建同名本地分支。未经明确新任务，不把历史流程重新激活为当前工作。

当前操作入口 README、文档索引和操作手册已转 main，修正不存在的 develop 及拼错的克隆地址。原任务工作树仍保持原分支、索引和文件；只有本次干净终审工作树的上游切换至 `origin/main`。其他本地旧分支可能显示远端已归档，不能直接 push 重新创建数百个历史分支；需要继续时先阅读本页，并从 main 新建短期任务。

## 最终验收口径

main 最终完整 SHA、清理后实际远端数量/残留分支、每批删除回执、337 标签读回、备份恢复、原脏文件哈希对比及 main 自身 CI 链接写入本地最终回执，避免提交内自引用 SHA。归档时的 strict xfail 已在后续[P2链接检查修复](../../reviews/final-local-review-20261011/p2-tracked-link-closure.md)闭环并移除标记，旧CI记录不改写。CI 的 CUDA skip 与 Linux/GPU/真实9B训练未验继续单列；归档成功不证明服务器或模型效果通过。
