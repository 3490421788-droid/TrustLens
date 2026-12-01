# Claim type state dict diagnostic activation proposal

## 授权依据与产品身份

- 前置整改产品：`3db305757d43b804f6ba63f59f663227bb2b5760`
- A 前置审核：`643d9c3039f5a1819e134ca900cbd583d471af98`
- A 前置裁决：LF、状态机、无环冻结、一次尝试消费及 proposal/tool 均 `PASS`
- 本轮产品：`7fc8063c1292b274f571e5284fd13e81ef8d0900`
- activation proposal：2,456 bytes、58 LF、0 CR、SHA-256 `5a953cf48f8c58ad43c234d76a4037a7be5a3a3d920bb6e8e257712b55d00561`

本轮严格限定为 A 允许的“制作下一份独立 diagnostic activation proposal”。没有创建生产 activation 文件，没有修改 `FROZEN_DIAGNOSTIC_ACTIVATION_SHA256=None`，也没有调用真实诊断入口。

## Proposal 绑定

proposal 精确绑定：

- 前置产品 SHA 与 A 审核 SHA；
- 原 diagnostic proposal SHA；
- 已通过工具 SHA；
- 独立 activation freeze 模块 SHA；
- MacBERT 模型锁 SHA 与 10 个成员计数；
- CPU、`max_attempts=1` 和全部禁止范围；
- 未来 activation 的精确七字段内容；
- 当前生产状态：activation 文件不存在、freeze 为 null、未授权、未消费；
- 真实模型、样本、tokenizer、CUDA、optimizer、forward/backward、指标、checkpoint、第二次 smoke 和训练均未执行。

未来 activation 通过其 `proposal_sha256` 绑定原 diagnostic proposal；原 proposal 再绑定已审核工具与模型锁。本 activation proposal 顶层同时绑定前置产品与本轮 A 审核，因此审查链可追溯。proposal 本身不构成生产 activation 或执行授权。

## Validator 与负向测试

validator 要求 UTF-8/LF、精确 SHA、普通文件、无重复 JSON 字段、递归字段集合/类型/值完全一致，并在生产 freeze 已存在时失败关闭。41 项专项覆盖产品/A 审核/工具/freeze 模块/模型身份漂移，CPU 与所有禁止范围扩张，requested activation 漂移，生产状态伪激活/伪消费，bool/int/float 类型漂移，重复字段、字节和换行漂移。

A 报告中的 Ruff TRY203 是已通过冻结工具内的非阻塞备注。本轮未修改该工具；直接清理会改变已通过工具 SHA 并重开 proposal/tool 审核，因此仅如实保留备注。

## 验证与边界

- proposal validator：`VALID_DIAGNOSTIC_ACTIVATION_PROPOSAL_NOT_ACTIVATED`；
- activation proposal 专项：41 passed；
- 与 diagnostic/backend 既有门禁联合：171 passed；
- Python 全仓：1103 passed、1 xfailed、1 个既有 Windows GBK warning；
- Ruff format/check、diff check、Git LFS、总账及机器摘要：通过；
- 生产 diagnostic activation 文件：不存在；
- 生产 freeze：`None`；真实权重访问与诊断执行：0。

下一步仅交 A 审核精确产品。即使 proposal 获批，仍须另建最终 activation 文件并再次交 A 做字节确认，再另做 freeze 提交与生产确认；在这些门禁完成前不得读取真实权重或执行诊断。
