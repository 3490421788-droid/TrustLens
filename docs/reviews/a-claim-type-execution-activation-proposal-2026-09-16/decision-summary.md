# A execution activation proposal 复核归档

- 被审产品：`8f806e7a2f0c82e145df117e455a8fc8f2e85837`
- A 审核：`4d085f8ebb28a6f66e07aab939cec677bf7e7920`
- 精确 2,155-byte proposal 内容：`PASS`
- validator：`CHANGES_REQUESTED`
- execution：`NOT_AUTHORIZED`

原 validator 使用 Python 对象普通相等，因 `True == 1`、`False == 0`、`1 == 1.0`，错误接受六类 bool/int、int/float 类型漂移。须改为递归精确类型比较并补负向测试。

本裁决不允许生成最终 activation，不允许加载真实权重、运行两样本、训练、计算指标或写 checkpoint。
