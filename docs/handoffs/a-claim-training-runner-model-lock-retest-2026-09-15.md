# A：runner 与模型锁四项 P1 定向复验

请固定 B 新回传的完整产品 SHA，仅复验 A `f339bf4c1de931a64829eb8fd83bb4aeda652850` 报告中的四项 P1。MacBERT 10 文件资产身份 PASS 和内部训练冒烟许可 APPROVED_RESTRICTED 不重审、不扩张；真实训练继续 NOT_AUTHORIZED。

## runner 发布故障

独立注入 stage mkdir、manifest 写、rename 前失败、rename 已成功后异常、成功后 claim unlink 失败。提交前须无本事务 claim/staging/final 残留；提交后不得反转 SUCCESS，残留 claim 必须与 final `publication.json` token 一致，并在同 run ID 下一次、模型读取前安全清理。替换为外来 claim token 时必须拒绝且不得删除。

## runner 身份授权

验证配置 Git SHA 与真实 repo HEAD 不同、配置 clean 但真实 dirty、`model.revision=main`、模型锁 SHA/许可 review SHA/模型名漂移均拒绝。确认 CLI 强制 `--repo-root`，模型锁为完整字节绑定，主权重 SHA 必须来自锁定条目。

## 模型锁与 Windows LF

复跑 A 原六项模型元数据漂移，并增加状态、用途角色、仓库 URL、loader、排除资产、许可 review SHA、未知/缺字段及 bool/int 类型漂移，均须拒绝。Windows 正常 checkout 后直接运行正式校验命令，锁应为 3259 bytes、77 LF、0 CR，SHA-256 `22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c`，J/D 任一独立官方 10 文件缓存均应通过。

请分别返回 runner 与模型锁工具 PASS 或 CHANGES_REQUESTED、完整 A 审核 SHA和独立探针结果。即使 PASS，也只关闭工具 P1；真实 backend、两样本运行冒烟及 execution activation 仍须后续独立完成，不得开训或计算指标。

B 本机：runner 17 passed、模型锁 13 passed、相关联合 58 passed、Python 全仓 932 passed/1 xfailed/1 个既有 Windows GBK warning；Ruff、format、diff、Git LFS、总账 write/check 均须在最终提交继续通过。
