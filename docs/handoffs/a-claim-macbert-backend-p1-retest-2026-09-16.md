# A 定向复验：MacBERT backend 两项 P1

请固定 B 新回传的完整产品 SHA，只复验 A `a2acd2ff4d7e64eae79463a44b8fbe94eae90872` 报告中的两项 P1。精确两样本集合与声明范围 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY` 不重审、不扩张；真实执行继续 `NOT_AUTHORIZED`。

## P1-1：activation 与精确请求绑定

1. 确认旧 `run_two_sample_step` 不再存在，唯一公开执行入口不接受 examples、seed、device、max_length 或 learning_rate。
2. 当前 `FROZEN_ACTIVATION_SHA256=null` 时，入口必须在读取 proposal/data/model、导入 torch/transformers 或调用任何模型校验前拒绝。
3. 在独立测试中临时注入一份精确 activation SHA，确认 proposal SHA/内容、activation 精确字段、批准态、产品 SHA、proposal/A backend/A activation 审核 SHA、v3/模型锁/许可 SHA、有序两样本、全部运行参数和禁止指标/checkpoint字段均绑定。
4. 对 null/false、未知/缺字段、类型漂移、proposal 字节漂移、任意样本、seed/max_length/learning rate/device/optimizer_steps/指标/checkpoint 漂移做负向探针；全部须在数据/模型访问前拒绝。

## P1-2：模型加载 TOCTOU

运行逻辑只接受运行私有精确模型快照。请分别在“预检后、tokenizer 返回前”“tokenizer 后、model 返回前”“model 后、forward 前”替换成员；每项都须被后续 pre-step 逐成员校验拒绝，`backward=0`、`optimizer_steps=0`。确认成功路径在 tokenizer/model/forward/backward/step 边界共执行多次身份复核。

## 边界

本轮只请返回 backend `PASS/CHANGES_REQUESTED`、两项 P1 独立探针及完整 A 审核 SHA。即使 PASS，也只允许后续制作单独 activation proposal；不得运行真实权重或两样本，不得训练、计算指标或写 checkpoint。
