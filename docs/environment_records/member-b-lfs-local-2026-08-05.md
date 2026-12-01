# 成员 B Git LFS 本机验证记录

> 验证日期：2026-08-05
> 仓库基线提交：`b87c99a`
> 结论：Git LFS 安装、仓库本地配置、路径匹配和 10 MiB 文件指针转换均通过；双机推送与拉取尚未执行，因此 `GATE-LFS` 不能标记为 `DONE`。

## 1. 环境与规则

| 项目 | 实测值 |
|---|---|
| Git LFS | `git-lfs/3.5.1`，Windows amd64 |
| 初始化方式 | `git lfs install --local`，仅修改当前仓库的 Git 配置与 hooks |
| 探针路径 | `data/cases/.lfs-probe/probe.png` |
| 命中规则 | `data/cases/**/*.png filter=lfs diff=lfs merge=lfs -text` |
| 探针大小 | `10485760` bytes（10 MiB） |
| 探针 SHA-256 / LFS OID | `e5b844cc57f57094ea4585e235f36c78c1cd222262bb89d53c94dcb4d6b3e55d` |

## 2. 本机验收结果

| 检查 | 结果 |
|---|---|
| `git lfs version` | PASS |
| `.gitattributes` 路径匹配 | PASS，探针的 `filter` 为 `lfs` |
| 10 MiB 探针写入 | PASS |
| 暂存对象为 LFS v1 指针 | PASS |
| 指针 `oid sha256` 与源文件 SHA-256 一致 | PASS |
| 指针 `size` 与源文件字节数一致 | PASS |
| 暂存区与临时文件清理 | PASS，仓库未残留探针文件 |

复验脚本为 [`scripts/verify_git_lfs.ps1`](../../scripts/verify_git_lfs.ps1)。脚本拒绝覆盖已有探针路径，验证结束后只撤销和删除它自己创建的固定临时文件。

## 3. 双机验收剩余步骤

1. 两名成员约定一个团队自有、可提交且大于等于 10 MiB 的正式测试图片或视频，不使用第三方模型权重；
2. 第一台电脑提交并推送，记录 Git commit、原文件 SHA-256、`git lfs ls-files` 输出和 LFS OID；
3. 第二台电脑正常拉取，确认得到的不是文本指针，并重新计算文件 SHA-256；
4. 两台电脑的 SHA-256、文件大小和 LFS OID 必须一致；
5. 将双机记录提交后，才把 `GATE-LFS` 改为 `DONE`。

本次没有把10 MiB临时探针提交或推送到远程，避免无意义占用团队 LFS 配额。
