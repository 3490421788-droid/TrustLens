# 已消费宣称类型 activation 撤销记录

## 范围

依据 A 结果审计 `facfcdfdb6106f199a1bbdb951506efa23e5825d`，本提交只关闭“已消费 activation 仍可重放”的 P1：

- 独立撤销产品：`2f2151877966d3eae314da55a34d20309aef14b7`；

- `scripts/claim_type_macbert_backend.py` 将 `FROZEN_ACTIVATION_SHA256` 从已消费 SHA 恢复为 `None`；
- 旧 proposal 与旧 activation 文件不修改，实测 SHA-256 仍分别为 `26be6b6e18fd8567665d0c46e6828c3100e93f8e983b6ab7592b2c9f9e85b4d4` 和 `69c4f8dce574ce3a0a28d8549814015c90b9754ce6fcc88d19f94d44cb15f203`；
- 不创建或批准新的 proposal/activation。

## 不可重放门禁

生产 `_load_authorization` 在任何文件读取前检查冻结常量。撤销后，旧 proposal/activation 直接返回 `EXECUTION_ACTIVATION_NOT_FROZEN`。

新增入口级回归同时替换并记录 `_read_frozen_json`、`load_frozen_examples`、`_load_owned_model_bytes`、`_load_runtime_dependencies`。调用唯一执行入口后四类触达列表为空，证明旧授权在 proposal/activation、数据、模型和依赖访问前失败关闭。

原有 activation 字节漂移单元测试改为仅在测试作用域临时注入已知 SHA，以继续验证漂移门禁；该 monkeypatch 不改变生产常量或产生执行授权。

## 验证

- Ruff format：4 files already formatted；
- Ruff check：通过；
- activation/backend 联合专项：91 passed；
- Python 全仓：1023 passed、1 xfailed、1 个既有 Windows GBK warning，用时 98.01 秒；
- 直接撤销探针：`frozen_activation=None`、`authorization_result=EXECUTION_ACTIVATION_NOT_FROZEN`；
- Git diff check：通过。

第一次全仓测试进程曾在上传测试区出现无 CPU 等待并被中断；对应单测随后独立 1 passed，重新运行完整全仓得到上述成功汇总。没有把中断运行记作通过。

## 禁止边界

本轮未读取真实权重、未诊断 missing/unexpected keys、未读取两样本、未初始化 tokenizer/CUDA、未创建 optimizer、未执行 forward/backward/step、未计算指标、未写 checkpoint、未创建新 activation 或再次执行 smoke。state dict 根因继续为 `UNRESOLVED`，真实权重诊断与第二次 smoke 继续 `NOT_AUTHORIZED`。
