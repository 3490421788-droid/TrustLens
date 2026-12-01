# A 宣称类型两样本失败结果审计归档

- 结果记录：`1a0de909ffcf13f94df346d2469fdaf9feac46a6`
- 原产品：`c180e3a79fa849fd74695c3fbc0b7d43b5ffd059`
- A 审核：`facfcdfdb6106f199a1bbdb951506efa23e5825d`
- 失败证据与授权消耗记账：`PASS / CONSUMED_NO_RETRY`
- state dict 根因：`UNRESOLVED`
- 第二次 smoke／真实权重诊断：`NOT_AUTHORIZED`
- 消耗后不可重放门禁：`CHANGES_REQUESTED (P1)`

A 接受 forward/backward/optimizer step 为 `0/0/0`，但限定为固定源码控制流推导；原始 `result.json` 三项仍为 `null`。新增 P1 是已消耗的旧 activation 仍能通过产品 `_load_authorization`，须先显式撤销并证明在 proposal/activation、数据、模型和依赖访问前失败关闭。

后续最小诊断只能先准备 CPU-only proposal 和合成测试；任何真实权重读取仍须 A 独立批准。即使以后诊断、修复通过，也必须使用新的产品 SHA、全新 execution proposal、全新 activation 和新的 A 生产确认，旧 activation SHA 不得复用。
