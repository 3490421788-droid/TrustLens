# Execution activation proposal validator 严格类型整改

## 审核输入

A `4d085f8ebb28a6f66e07aab939cec677bf7e7920` 对产品 `8f806e7a2f0c82e145df117e455a8fc8f2e85837` 裁决 proposal 内容通过、validator `CHANGES_REQUESTED`。缺陷是普通 Python 对象相等会把 bool/int 和 int/float 的等值对象视为相同。

## 整改

validator 改为递归严格比较：每个节点先要求实际值与期望值的 Python 类型完全相同，再分别核对 dict 精确字段集合、list 长度/顺序和叶子值。错误保留 `SCOPE_MISMATCH` 总类并明确标记 `TYPE/FIELDS/LENGTH/VALUE` 及节点路径。JSON 解析同时拒绝任意层级重复字段。

新增 12 项显式类型漂移探针，覆盖 optimizer_steps、seed、max_length、两个 runtime bool、requested/production authorization 以及五项 guardrail；`True↔1`、`False↔0` 和 `int↔float` 均拒绝。另补重复 JSON 字段探针。原 proposal 文件保持 2,155 bytes、60 LF、0 CR、SHA-256 `cc98321c0e8ca5d5eecb6e54d6638452d5f5f1c92d927bb807ff79f0c34fb768`，内容未改。

本地验证：validator 专项 `36 passed`、与 backend 联合 `69 passed`、Python 全仓 `1001 passed, 1 xfailed, 1 warning`；warning 为既有 Windows GBK 子线程读取问题。总账保持 12 records、1,395 units、574 source refs、567 unique hashes。

## 边界

生产 `FROZEN_ACTIVATION_SHA256` 仍为 `None`，未生成最终 activation，未读取或反序列化真实权重，未运行 forward/backward/optimizer、训练、指标或 checkpoint。
