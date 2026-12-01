# A 独立审查 B-VISION-01 IML-ViT 合同

- 被审基线：`b/B-VISION-01@1010f2615e46765933e40983f1e204482ea89216`
- 当前集成交叉复核：`integration/INT-M2-UNIFIED@6b1c39de45583af64b5c4eecade0d2e837451efb`
- 结论：`CHANGES_REQUESTED`
- P1：2
- P2：0

## 已通过

- 原始图片字节在解码前按 `CaseImage.sha256` 校验，同一不可变字节通过 stdin 交给隔离 worker。
- 源码 commit、源码干净状态和 checkpoint SHA-256 有启动门禁。
- 冻结上游 `get_albu_transforms("pad")` 与 Evidence 一致：右/下 top-left 零填充、ImageNet normalize、左上 1024×1024 crop，无 resize。
- `input_sha256`、单图 `source_ref`、结构化 transform chain、未校准分数和限制说明符合 Evidence 1.1。
- 私有真实 Run 包中的 mask 为 `L / 1024×1024`，SHA-256 `f0d63325...`；量化后阈值面积占比 `0.03746223449707031` 与 raw JSON 精确一致，均值差 `0.0003052` 符合 8-bit 量化预期。
- 指定分支专项 `8 passed`，Python 全仓 `229 passed`；Ruff check/format 通过。

## P1-1：mask 与 raw/Evidence 的语义完整性未闭合

`IMLViTResult` 只检查字节非空和自报数值范围，后端只做 base64 解码；没有解码 PNG、校验 mode/尺寸，也没有从最终 PNG 复算阈值面积并与 raw JSON/Evidence 交叉核对。

A 探针提供合法的全白 `L / 1024×1024` PNG，同时自报 `mask_max=0.1`、`fraction_above_threshold=0.0`。系统仍发布 Evidence，关系为 `insufficient`、风险分为 `0.0`，而实际量化掩码阈值面积为 `1.0`。该缺口在最新集成 `6b1c39d` 仍可复现。

验收条件：发布前解码 mask，严格校验 PNG、单通道、1024×1024、shape/阈值；从掩码像素复算可复核指标并按明确量化容差与 raw 字段闭合。矛盾时返回稳定 `MODEL_OUTPUT_INVALID`，零正式 Artifact/Evidence。

## P1-2：指定任务分支缺少其交接材料所述事务补强

精确基线 `1010f26` 在写入 Artifact 后才构造/校验 Evidence；注入落盘后校验失败时，正式 Artifact 目录仍保留。其 CLI 也在 Artifact 发布后才写 Evidence/运行 JSON，任一输出写入失败会留下半套正式结果。

这些顺序问题已在后续 INT-M2 集成分支中部分补强，但没有回到本次指定的 B-VISION 冻结分支。B 可选择把已审补强回填任务分支，或提供包含等价修复的新精确审核基线；不能用另一分支的实现替代对 `1010f26` 的通过结论。

验收条件：Evidence 合同校验发生在发布前；Artifact 落盘后哈希失败整组回滚；CLI 的 Evidence、runtime 和 Artifact 由同一排他事务提交/回滚，并覆盖写入冲突与可重试。

复现探针：`tests/unit/reviews/test_a_review_queue_probes.py`。

本机没有冻结 IML-ViT 源码/权重，因此未重新执行模型推理；这不影响上述合同与真实产物复核，也不被表述为跨机真实推理通过。
