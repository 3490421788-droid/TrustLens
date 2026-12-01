# 宣称类型两样本 production activation 冻结记录

## A 授权范围

A `bcc06581c2cfa492795339eacdea1a4512b3b7a9` 已确认产品 `0c112e4b5eddbb16ebb6ec5513ad5c7cd0a4dca3` 中的最终 activation 文件 `PASS`，只批准在下一独立提交写入其 SHA 并补直接回归测试。冻结提交后仍须再次交 A 做生产确认。

## 独立冻结产品

产品 `c180e3a79fa849fd74695c3fbc0b7d43b5ffd059` 仅将 `FROZEN_ACTIVATION_SHA256` 从 `None` 改为 `69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203`，并调整直接回归测试。activation 文件保持 1,680 bytes、43 LF、0 CR及同一 SHA；backend 其他合同、数据、模型、样本和 runtime 无改动。

直接回归确认冻结常量与已审文件逐字节 SHA 一致、精确 proposal/activation 可通过授权合同、任意 activation 字节漂移在数据和模型访问前拒绝；候选/proposal validator 明确报告生产已经冻结。联合专项 `91 passed`，Python 全仓 `1023 passed, 1 xfailed, 1 warning`，warning 为既有 Windows GBK 子线程读取问题。

## 边界

本轮未调用真实执行入口成功路径，未读取或反序列化真实权重，未运行两样本、forward/backward/optimizer，未训练、计算指标或写 checkpoint。A 对 `c180e3a...` 完成生产确认前，治理状态继续为 `NOT_AUTHORIZED`。
