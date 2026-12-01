# A MacBERT backend owned bytes 定向复验归档

- 被审产品：`95c61babd8e32a87943d08dd858ee86a08e7c41f`
- A 审核：`57021937462d894eceda739854d453c0cc5242c7`
- P1-1 activation／精确请求绑定：`PASS/CLOSED`（沿用前轮）
- P1-2 模型加载 TOCTOU：`PASS/CLOSED`
- execution：`NOT_AUTHORIZED`

A 确认读取阶段对 tokenizer／权重的瞬时替换均在依赖导入前拒绝，forward、backward、optimizer step 全为 0；取得 owned bytes 后再替换磁盘文件无法进入 loader。专项 33、联合 74、全仓 965 passed／1 xfailed。

backend 两项 P1 至此全部关闭。本裁决只允许下一步另做 execution activation proposal，不得直接加载真实权重、运行两样本、训练、计算指标或写 checkpoint。
