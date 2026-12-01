# runner 与模型锁四项 P1 整改记录

## 发布事务

claim 与 `publication.json` 使用同一不可猜测 token，staging→final 原子 rename 为提交点。提交前的 stage 创建、manifest 写入和 rename 失败仅清理本事务精确 token 拥有的 staging/claim；若 rename 已实际提交后才抛错，以 final 内 token 确认提交，不反转成功。提交后 claim 清理失败不再让成功调用报失败，保留可验证债务；同 run ID 下次调用在读取模型前比对 final marker 与 claim token并安全收口。外来 token 永不删除。

## 真实身份与授权

runner 通过明确 `--repo-root` 独立读取 `git rev-parse HEAD` 和 `git status --porcelain`，与配置 SHA/clean 声明比较。模型名、40 位固定 revision、完整候选锁 SHA `22054c7b…8c9c` 和 A 许可 SHA `f339bf4…52850` 均精确绑定；`main` 等浮动 revision、假 HEAD、实际 dirty、任意许可字符串均拒绝。主权重 SHA 还必须存在于已绑定锁的 `pytorch_model.bin` 条目。

## 模型锁

锁状态已记录资产身份 PASS 与许可 APPROVED_RESTRICTED，并绑定 A SHA。校验器同时验证完整锁字节 SHA 与所有关键元数据精确类型和值；A 报告中的模型 revision、代码 commit、两项许可、语料说明和模型名六类漂移全部拒绝。`.gitattributes` 将 `models/*.lock.json` 固定为 `text eol=lf`，已提交锁直接回归 CR=0/LF=77/3259 bytes。

## 验证

- runner：17 passed
- 模型锁：13 passed
- 合计：30 passed
- 相关训练/锁/总账联合专项：58 passed
- Python 全仓：932 passed、1 xfailed、1 个既有 Windows GBK 子线程读取 warning
- J 盘真实缓存：10/10 文件、411,993,325 bytes、逐文件 SHA 通过

本整改不实现真实 backend，不运行模型训练或两样本冒烟，不计算指标，不改变盲测集合或正式 Manifest。
