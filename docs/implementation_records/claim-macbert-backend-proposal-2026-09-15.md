# MacBERT 真实 backend 与两样本运行提案记录

## 已确认前置

A 在 `7847703c3cfe2eab070583c6e5541187e12709ed` 对产品 `ad0e3705c846ba852abf6d3a2337357143464183` 给出 runner 与模型锁工具 `PASS`。模型资产身份沿用 `PASS`，许可沿用 `APPROVED_RESTRICTED`；真实执行未授权。

## 本轮准备

- 新增未接通启用入口的 MacBERT 多标签 backend 候选；仅支持 CUDA、锁定本地文件、五标签头和单个 optimizer step。
- backend 对 60 行 v3 的完整 SHA、A 数据审核 SHA、行 schema、文本哈希、开发用途、来源/许可边界进行失败关闭校验；只选择两个 ID+文本 SHA 精确成员。
- 两样本提案选择一个 `medical+endorsement` 多标签样本和一个全零样本，且来自不同 recipe group；Git 中不含正文。
- 提案固定 `execution_authorized=false`、activation review SHA 为 null，不评测、不选阈值、不早停、不发布 checkpoint、不产生正式指标。

## 本地验证

- backend 专项 11 passed；其中真实运行路径以 fake torch/transformers 验证离线加载参数、标签张量、反向传播、单步 optimizer 和非指标回执，并验证只复制锁内成员到不可覆盖的运行私有模型快照。
- 私有 v3 精确字节读取：60 行完整校验通过，两个样本 ID/文本 SHA/标签向量闭合。
- J 盘 MacBERT 真实缓存仍为 10/10 成员，锁 SHA、revision、许可 SHA 一致，`training_authorized=false`。
- Python 全仓 `943 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题。

未加载真实 backend，未运行两样本，未训练，未计算指标，未写 checkpoint。下一步只交 A 审 backend 工具和两样本运行范围；通过后另建 execution activation proposal。
