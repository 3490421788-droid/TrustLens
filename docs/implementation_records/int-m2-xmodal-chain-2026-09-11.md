# INT-M2 跨模态 Evidence 统一调度接入

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 状态：代码接入和合同回归通过；当前主机缺少冻结模型快照，真实 HTTP 跨模态实跑未完成。

## 本轮接入

1. `ApiSettings` 新增默认关闭的 `xmodal_enabled`，并显式配置运行解释器、SigLIP 2 与 Qwen3.5-4B 冻结目录。
2. 跨模态在 OCR、FACE、可选 CO-SPY/AIDE 和评论之后运行；CLI 通过 `--upstream-evidence` 接收本次临时目录中的真实 Evidence 快照，不从数据库猜测或拼装上游结论。
3. 跨模态 Evidence 与其他模块共享 `case_id`、`run_id`、Artifact 根和事务回滚所有权；Runner、合同或 Artifact 哈希失败时整次分析拒绝持久化。
4. Run 新增 `cross_modal` 完成模块；Report 第四维在模型未启用时保持 `insufficient`，有结论时只引用跨模态 Evidence，不再用 OCR/FACE ID 冒充语义模型输出。
5. 关系为 `contradicts` 的跨模态 Evidence 进入 `conflicting_evidence_ids`，不同时出现在 `supporting_evidence_ids`；`unknown/insufficient` 继续报告“缺少可判定结果”。
6. 融合版本更新为 `int_m2_xmodal_rules_v1`。跨模态风险分仍为 0，不把 SigLIP 相似度或 Qwen 自报判断转成造假概率，也不抬高整案风险。

## 验证

- 新增调度顺序测试验证调用顺序为 OCR → FACE → XMODAL，且跨模态命令收到两份上游 Evidence 路径。
- 新增模型路径门禁测试：解释器和两个冻结快照缺一即拒绝启动。
- 新增 Report 测试：第四维完成、Evidence ID 唯一归属、冲突引用分流、缺失信息关闭以及整案风险不被跨模态 0 分改变。
- 跨模态/真实调度定向：42 passed。
- Python 全仓：462 passed。
- 相关文件 Ruff check 与 format check：通过。

## 当前主机实跑边界

只读检查未发现历史记录指定的 `/path/to/miniforge3/envs/trustlens-a-py311/python.exe`、`/path/to/trustlens/model_cache/siglip2-so400m-patch14-384`、`/path/to/trustlens/model_cache/qwen3.5-4b`，J 盘常见模型目录也未发现两个冻结快照。因此本轮没有启动下载、没有改用未锁定模型、没有生成伪造的真实运行证据。

已有独立分支历史记录证明跨模态 Adapter 在原机器上真实运行并通过独立复验；该事实不能替代当前 INT-M2 提交在当前主机上的真实 HTTP 联合运行。恢复冻结模型后，应使用 `case_smoke_011` 执行一次同 Run HTTP 链，并复核两个跨模态 Artifact 路径与 SHA-256。

## 下一步

1. 为已验收 RAG 链增加正式 Evidence Adapter 和事务化 Artifact，再接入同一调度器。
2. 盘点 `b/B-VISION-01` 最新提交与 INT-M2 合同差异，决定迁入范围。
3. 冻结模型可用后执行正常、风险、证据不足和模块失败四类真实 HTTP 流程。
