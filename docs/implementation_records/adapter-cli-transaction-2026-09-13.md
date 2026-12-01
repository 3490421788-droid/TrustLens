# 正式 IML CLI 事务回归增量（2026-09-13）

在 `b22e913a7f9e7dbcaddd3dfe5893fb355a46ec0b` 整改之后继续完善实际 CLI 路径覆盖，无新增模型依赖或正式数据准入。

直接调用 `scripts.run_iml_vit_adapter.main()`，使用实际 argparse 参数校验与 Case/Run JSON 解码，只替换模型 backend，不替换 Adapter、发布、哈希校验和回滚实现。

四个场景：成功；模型执行失败；runtime health sidecar 生成失败；发布后 Artifact 验证失败。联合 claim 计数确认每轮只有一次取得，正式文件在同一个 finalize 之前不存在，Artifact 目录已就位；失败后 Evidence/runtime/Artifact 回到旧版本，marker 被释放，修正后同路径重试成功且不残留备份与 staging。

验证命令：`python -m pytest tests/unit/adapters -q`、`python -m pytest -q`、`python -m ruff check .`。

本轮实际结果：156 passed；622 passed/1 xfailed（既定延期 P2）；Ruff 通过。该结果证明工程合同，不证明真实 IML 模型效果、正式评论阈值或促销误报率。未创建 PR、未合并 main，A 独立复验待定。
