# 本地仓库导航整理与保留记录（2026-09-13）

## 范围和结果

按用户要求整理本地仓库，但不影响后续工作。工作区根 `/path/to/workspace` 不是Git仓库；当前集成入口为 `competition-of-loreal-int-m2`，整理前HEAD为 `c8bb1911e79c54f35f93c4890746e1fbad282738`。项目开发继续暂停等待A，本次不启动P1，不改变冻结待审包、标签、用途或Manifest。

本次更新工作区README与WORKSPACE当前入口，将旧快照明确标为历史；新增本记录及文档索引/看板入口，同步两份本地项目记忆。没有删除、移动、重命名文件或工作树，没有清理缓存、切换分支、重写历史、自动提交其他工作树修改或更改权限。未宣称释放磁盘空间。

## 工作树盘点

实际执行 `git worktree list --porcelain`，逐顶层含 `.git` 的目录执行 `git status --porcelain`、`git rev-parse HEAD`及忽略文件清单计数。共20个关联工作树，另有1个独立旧仓库（共21个顶层Git入口）。以下HEAD为整理前快照，不是实时状态或删除许可。

| 目录 | HEAD短值 | 未提交状态 |
|---|---|---|
| competition-of-loreal | 64a2805 | 1个未跟踪文档，保留 |
| competition-of-loreal-int-m2 | c8bb191 | 干净，本轮仅文档整理 |
| competition-of-loreal-batch2-cases | 3ca8758 | 干净 |
| competition-of-loreal-image25 | 0029aa5 | 干净 |
| competition-of-loreal-b-review-01 | 37c679c | 6项评论行为实验修改，保留 |
| competition-of-loreal-aigc-fix | 38bbb0a | 干净 |
| competition-of-loreal-upload-review | 3c21418 | 干净 |
| competition-of-loreal-xmodal-review | a994c11 | 干净 |
| competition-of-loreal-kb-rag-review | 69b432f | 干净 |
| competition-of-loreal-int-m1-review | 351bff0 | 干净 |
| b-data-verify-2026-09-07 | 3fe6eba | 干净、detached |
| review_behavior_probe_37c679c | 37c679c | 干净、detached |
| competition-of-loreal-int-m1-retest | bdbb3cb | 干净、detached |
| competition-of-loreal-int-m1-retest2 | 6cc54d7 | 干净、detached |
| competition-of-loreal-kb-rag-retest | 4fc9a3f | 2个KB文件修改，保留 |
| competition-of-loreal-kb-rag-retest2 | 494aad3 | 2个KB文件修改，保留 |
| competition-of-loreal-kb-raw-review | c745680 | 2个KB文件修改，保留 |
| competition-of-loreal-rag-model-review | 2f90735 | 干净、detached |
| competition-of-loreal-xmodal-retest | 65e51a8 | 干净、detached |
| competition-of-loreal-xmodal-retest-final | cbdfca5 | 干净、detached |
| .github-worktree | 3f24c49 | 干净、独立旧仓库 |

## 必须保护的未提交内容

- 主数据工作树：`docs/b-data-60-real-photo-collection-requirements-2026-08-30.md`。
- 评论工作树：`docs/review-presentation-contract.md`、`configs/experiments/review_behavior_candidates_v1.json`、`docs/implementation_records/b-review-behavior-experiment-2026-09-06.md`、`scripts/evaluate_review_behavior_experiment.py`、`src/review_forensics/behavior_experiment.py`、`tests/unit/review_forensics/test_behavior_experiment.py`。
- 三个KB历史复验工作树各自的 `data/kb/chunks.jsonl` 与 `data/kb/sources.jsonl`。即使文件名相同，也不能假定修改相同或丢弃。

## 目录和产物保留边界

Git干净不代表没有私有内容。集成工作树有54,271个忽略文件，部分历史应用工作树也有约5万个；本轮只是文件清单计数，不是磁盘大小、唯一文件或删除安全性审计。`web/node_modules`、缓存、数据库、环境与模型产物均可能支持后续复跑，不清理。

- `private_intake/`：来源、原图、授权、审核包和回执；保留所有冻结路径及哈希，不进入Git/Git LFS。
- `review_packages/`、`synthetic_probes/`、`external_auxiliary/`、工作区 `data/`：保留原位置，不能用目录名推定许可或正式准入。
- 集成工作树 `artifacts/`、`output/`、`trustlens.db`、环境配置、模型与缓存：不删除、不迁移。不得读取或发布密钥/评论正文作为整理记录。
- 顶层旧资料与空占位目录：不删除；未做全量递归体积与引用审计。

后续如需释放空间，须另行核对唯一文件、进程占用、待审引用、忽略产物和恢复方案，再确认精确目标。禁止 `git clean`、批量移动工作树或以HEAD相同为由删除。

## 验证与后续恢复

本次仅文档改动，验证内部链接、差异格式、素材总账及冻结私有包完整性；不把文档检查宣称为模型训练或效果测试。收到A结果后，先按机器总账逐批登记回传，再决定准入/整改；不从历史导航恢复旧的19组手拍来源或未保留URL商品页的正式用途。
