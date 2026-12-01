# 仓库整理、冲突取舍与 CI 续审（2026-10-11）

本轮在终审基线 `2193618599a0edc8eca9ccd844be3e710492c811` 上继续用户明确授权的备份、分支整理、CI 和看板更新。只向既有私有仓库 `3490421788-droid/competition-of-loreal` 的 `integration/INT-M2-UNIFIED` 普通快进推送；`main` 仍是默认分支。未修改仓库可见性、保护、共享、计费或凭据。

## 恢复保护与整理原则

远程初始 337 heads（335 个独有 SHA），含 PR 引用的完整镜像有 339 命名引用。独立 `git clone --mirror` 后创建 `git bundle create --all`；从该 bundle 再克隆到第二个隔离目录，执行 `git fsck --full`，逐一比较全部引用及完整 SHA，均通过。Bundle 包含完整历史、无外部前置提交依赖。

备份包 `repository.bundle` SHA-256：`66826a17417bfee4a6fac51b8c4206771676c738b80ce2a9ce62070b006f4164`。本地位置见本地交付回执；此文不把私有备份上传到 Git。Git bundle 不含 LFS 内容、未提交工作树文件或私有模型/数据，未声称其覆盖这些材料；原工作树和私有材料均保留。

恢复演练命令（目录由接收者配置；命令已实际执行，非仅提供建议）：

```powershell
git clone --mirror <EXISTING_REMOTE> <BACKUP_ROOT>/repository.git
git -C <BACKUP_ROOT>/repository.git bundle create <BACKUP_ROOT>/repository.bundle --all
git -C <BACKUP_ROOT>/repository.git bundle verify <BACKUP_ROOT>/repository.bundle
git clone --mirror <BACKUP_ROOT>/repository.bundle <RESTORE_ROOT>/restored.git
git -C <RESTORE_ROOT>/restored.git fsck --full
git -C <RESTORE_ROOT>/restored.git for-each-ref '--format=%(refname) %(objectname)'
```

若确需恢复某个已归档分支，先核验远端同名分支仍不存在，再从恢复镜像用 `git push <EXISTING_REMOTE> <OLD_SHA>:refs/heads/<BRANCH>` 普通创建；不要覆盖他人后来创建的同名分支。本轮没有执行恢复推送。

清理前重查 20 个已知 Git common directory 的工作树占用、开放 PR、远端保护字段及完整 SHA。仅删除已确认替代的分支名称，不删除提交对象、工作树、本地分支或未提交文件。每次删除使用只含删除 refspec 的旧 SHA lease，作 compare-and-delete；没有向现有分支发送非零替代 SHA 或强推历史。冻结/审核/回滚和独有实验分支保留。

最终远端 heads **337→327**，10 个目标分支均独立读回确认不存在。精确前后清单、旧 SHA、原因及异常回执见 [远端整理清单](remote-cleanup-inventory.csv) 和 [恢复/删除证据](cleanup-evidence.json)。OCR、UI、Face 和数据读取工具分支的删除命令返回引用不可解析，但随后独立 `ls-remote` 确认不存在；原始非零结果保留，不能写成这些命令成功。其余 6 次删除命令返回成功。没有意外分支缺失。

## 根据实际实现作出的取舍

| 分支/冲突 | 判断与当前保留实现 | 复验依据 |
| --- | --- | --- |
| 早期 KB、OCR、Schema、UI、XModal、Face、INT-M0/M1 | 当前基线包含这些功能以及后续校验、证据和 UI 改进；没有独有提交，且无工作树/PR占用。归档旧分支名，不倒退代码 | 全量 Python、前端、schema/API/adapter 回归；独立备份和当前源文件差异 |
| `codex/a-demo-closure-20260928` | 保留当前 `AnalysisPage.tsx`：fixture 显示“固定演示／未运行模型”，终态未启用模块不再一直等待；旧 UI 的终态文案不采用 | `web/src/App.test.tsx` 两个新增边界测试，前端全量 21 通过 |
| `codex/server-dataset-tools-2026-10-09` | 工具代码已完整合入且字节相同；采用当前数据用途、训练范围和看板说明 | `scripts/server_dataset_tools` diff 为空；读取与完整性合同测试 |
| `codex/server-dataset-pack-20261009` | 打包工具代码已合入且字节相同。但祖先树包含后被撤销的 58 Case/准入/旧训练门，不能当作“全部有效”删除审计身份；此分支保留 | `scripts/server_dataset_pack` diff 为空；整树失败 63 项和普通 revert 保留 |
| `a/A-API-01` | 身份校验补丁已等效进入当前树（`git cherry` 为 `-`，`repositories.py` diff 为空）；无需再制造一次合并。保留独立历史审核分支 | API Report/Run/Case 回归 |
| `b/B-VISION-01` | 保留当前发布前哈希绑定、发布后校验、IML mask/原始 JSON 一致性和事务回滚；旧 adapter 补丁已被覆盖或后续增强。旧树整体覆盖会丢失这些保护 | adapter 发布后改写测试、IML 语义测试及全量回归 |
| `b/B-EXP-01` | adapter 部分已有更完整实现，但旧 `src/experiments` 通用命令执行/训练 runner **尚未合入**，不能声称全部覆盖。它提供可配置 command/environment 和独立 schema 1.0 的另一执行平面；本次保留当前 Agent 编排与受限 Claim60 入口，不新增未经当前数据/冻结合同验收的执行路线。分支与独有代码完整保留 | 逐文件比对；runner 的配置、输出和恢复协议须单独移植与回归后才纳入，未运行其旧实验测试 |
| Claim60 GPU/NSP 旧启动分支 | 保留当前 `local.py` 的显式设备选择、CUDA 初始化后才复位统计、不可用时拒绝且不偷降 CPU、dtype/峰值记录；旧分支没有这些完整修复 | tiny invented MLM/NSP CPU 测试；本地 GPU 合成测试；无生产模型训练 |
| Claim60 全历史 vs 最小运行依赖 | 全树试合并 242 文件、63 项失败，涉及 12→58 manifest、缺失私有 Case、旧哈希和元数据拒绝顺序。保留普通 revert 与精确 25 文件运行依赖集，不把弱标签/其他任务 test 改成真值 | 原失败日志；最小依赖 128 通过；随后全量 1272 通过/1 xfail |
| 旧 CPU S2/S3/Q/U/readiness、R2/P1/materialization、历史 24 拒绝门 | 这些是不同冻结身份/审批/合成实验合同，不是可互换的新旧实现。当前不执行自动接力，不激活历史受限数据入口；保留其独有合同和审核引用，不批量“ours/theirs” | 逐支独有提交和路径清单；历史失败、冻结 SHA 和当前运行依赖检查 |
| 仅含审核、申请、首训报告的独有分支 | 保留其固定身份，当前看板引用真实已完成结果而不把旧申请重新列成前置待办；不改写旧审核结论 | [独有分支取舍明细](unique-branch-decisions.csv) |

## GitHub CI 配置与限制

身份 `M10-Z` 有既有仓库 push/workflow 权限，没有 admin/maintain 权限。Actions 设置和账单读取返回 404；rulesets 读取返回功能/套餐限制 403，未伪称已读到完整规则或剩余额度。现有权限实际可以触发托管作业，因此没有请求开通权限、计费或部署 self-hosted runner。

工作流 [.github/workflows/ci.yml](../../../.github/workflows/ci.yml) 只授 `contents: read`；官方 Actions 固定完整 SHA，checkout 不保留凭据，测试禁止 Hugging Face 联网下载。只读取已有 Git/LFS 演示材料，不读取本机私有目录、模型或共享盘。依赖 [requirements-ci.txt](../../../requirements-ci.txt) 固定直接版本；CPU Torch 来自官方索引。PaddleOCR/MediaPipe 只安装无依赖发行包供现有未类型化导入解析，测试使用替身，不能视作这些真实后端启动验收。

| 作业 | 检查 | 明确不覆盖 |
| --- | --- | --- |
| Windows CPU | Ruff、Mypy、`pytest tests scripts/server_dataset_pack/test_build.py -q -ra`；完整历史 checkout 供 Claim60 固定 Git blob；JUnit 上传 14 天 | CUDA 两项预期 skip；真实模型、私有数据、长训练、GPU/驱动、Linux Python 部署 |
| Ubuntu 前端 | Node 24.18.0、pnpm 11.20.0、frozen lockfile、21 测试、ESLint、TS/Vite 生产构建 | 真实后端端到端、服务器与浏览器现场验收 |

初次运行 [38115992627](https://github.com/3490421788-droid/competition-of-loreal/actions/runs/38115992627) 在 `cda30d7c769552d58f36677e2f11cc5f75b8d3a0`：前端成功，Python setup 失败（官方没有 Windows 3.11.15）。修复使用官方最新可用 Windows 3.11.9；本地 Conda 3.11.15 验收单列，二者不混称相同环境。后续及最终 SHA 的真实终态见本地最终回执与 [Actions 运行列表](https://github.com/3490421788-droid/competition-of-loreal/actions/workflows/ci.yml)。最终提交后的远端 SHA/CI 回执保存在本地，避免文档内自引用 SHA 导致无限变更。

第二轮 [38116124986](https://github.com/3490421788-droid/competition-of-loreal/actions/runs/38116124986)，对应 `4ee28828732a73fe0945e1d7381ff22b0b7e339b`，真实终态 **success**：Python **1270 passed / 2 skipped / 1 xfailed / 11 subtests passed**，95.46 秒；Ruff 通过，Mypy 67 source files 通过；前端 21 测试、lint、生产 build 通过。两个 skip 均为 CUDA 合成测试，不能视为 GPU 验证。此次日志已下载留存，后续文档收口提交仍需核验其自身 CI。

已知 strict xfail 仍为 P2：文档链接审计可接受本地存在但未跟踪的目标文件。它没有被删除或假报通过；发布证据还需用干净检出核对。服务器后续门槛与下一步见 [当前看板](../../项目执行看板.md)。
