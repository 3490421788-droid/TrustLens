# MacBERT backend 不可变 owned bytes 整改记录

## 审核输入

A 在 `ce4725150084157552c10b1808d28f122c407a81` 对产品 `810687dc4b337de7328511607c6ead974d6d495a` 裁决 P1-1 `PASS/CLOSED`、P1-2 `CHANGES_REQUESTED/OPEN`。独立瞬时替换探针可令 transformers 读取篡改文件，再于后续路径校验前恢复，因此七次路径复核不能关闭 TOCTOU。

## 整改

1. 保留已通过的唯一公开入口及完整 proposal/activation 身份绑定；生产 `FROZEN_ACTIVATION_SHA256` 仍为 `null`，默认在数据、模型和依赖访问前失败关闭。
2. 删除供运行时反复重开的路径快照接口。模型门禁先校验精确锁、目录成员集合和 reparse 边界，再将每个锁定成员读取一次；每份 bytes 在进入进程所有权时立即按锁内长度和 SHA-256 校验，并存入只读 `MappingProxyType`。
3. tokenizer 只从已验证的 `tokenizer.json` owned bytes 构造，配置只从 `config.json` owned bytes 构造；模型结构由配置创建，权重只从 `io.BytesIO` 中的 `pytorch_model.bin` owned bytes 反序列化。运行依赖不再接收模型目录路径，磁盘文件在所有权取得后的替换不能改变 tokenizer/model 实际消费的字节。
4. 负向探针在 owned-byte 读取时临时替换 tokenizer 或权重，均因成员哈希不符而在导入运行依赖、forward、backward 和 optimizer 前拒绝；加载阶段替换并恢复磁盘文件时，假 loader 仍只收到批准的 owned bytes，证明可变路径已从消费链移除。

## 边界

本实现未加载真实 MacBERT 权重、未执行两样本、未训练、未计算指标或写 checkpoint。精确两样本仍只是 proposal-only；只有 A 对本 P1 定向复验通过后，才能另行制作 execution activation proposal。

## 本地验证

- backend 专项：`33 passed`；训练前置联合专项：`74 passed`。
- Python 全仓：`965 passed, 1 xfailed, 1 warning`；warning 是既有 Windows GBK 子线程读取问题。
- Ruff scoped check、全仓 Ruff lint、`git diff --check`、Git LFS fsck 通过；全仓 format check 仍报告 35 个既有未格式化文件，本轮相关两个 Python 文件的 format check 通过，未机械改写无关历史文件。
- 总账与库存审计：12 records、1,395 units、574 source refs、567 unique registered hashes；render check current。
