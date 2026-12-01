# 2026-10-11 静态检查闭环

首轮11项mypy错误所在文件与原main基线没有差异，但历史存在不作为忽略理由。本次逐项修复如下；原始失败日志仍保留。

| 原位置 | 数量 | 原因与运行风险 | 修复 |
|---|---:|---|---|
| `src/demo/replay.py:204` | 1 | 已验证SHA的str类型未传递给检查器；没有因此放宽输入校验。 | `_valid_sha256`返回`TypeGuard[str]`，原验证表达式不变。 |
| `src/adapters/ppocr.py:269` | 1 | OCR坐标被标为object，无法验证迭代形状。 | 使用精确`OCRLine` TypedDict，删除失效ignore。 |
| `src/adapters/ppocr.py:491` | 2 | 同一object字典导致confidence转换和sum推导错误；原运行值由float构造。 | TypedDict将confidence固定为float，计算与输出字段不变。 |
| `src/adapters/ppocr.py:646` | 1 | 第三方PaddleOCR没有stubs或py.typed，不是安装失败。 | 只在该第三方import标注`ignore[import-untyped]`；其他类型检查照常。 |
| `src/claims/model_rag.py:64,105` | 2 | 延迟模型字段被推导成None，encode/predict调用不可验证。 | TYPE_CHECKING中导入具体模型类型并标注可空字段；重排输入复制为上游PairInput批次，不修改调用者列表。 |
| `src/claims/qwen_review.py:105,108,115` | 3 | 模型和tokenizer延迟加载类型未声明。 | 具体可空模型/tokenizer类型；对上游GenerationMixin组合类型使用明确cast，不用Any绕过。解码非字符串显式拒绝并新增正反两个合成测试。 |
| `src/adapters/claim_rag.py:68` | 1 | list不变性与Literal状态列表冲突，函数实际上只读。 | 接受`Sequence[str]`，保留判断行为。 |

`mypy src services`最终检查67个源文件无错误。没有全局disable_error_code、ignore_missing_imports或批量Any替代。额外Qwen解码边界测试使用Mock合成输出，不加载真实模型，不能当模型效果验证。

## 冻结文件Ruff约束

`scripts/diagnose_claim_type_model_state.py:291` 的冗余except/re-raise没有额外异常处理行为，但文件被 `configs/experiments/claim_type_state_dict_cpu_diagnostic.proposal.json` 和 `configs/experiments/claim_type_state_dict_diagnostic_activation.proposal.json` 的完整哈希绑定。其SHA-256仍为 `02eec121d484f75c6b52fc7cbb60e13ab957cbf06ae28daa11e1f5d2b09ceae1`，未改源码、proposal、activation或绝对路径合同。

新增 `ruff.toml` 仅对这个文件豁免TRY203，记录原因与固定哈希。修改前后413条启用规则逐项一致，其他文件和规则不豁免。按仓库配置执行完整Ruff通过；脱离配置的零例外lint仍会指出该历史冗余。无须用户授权解冻；若未来要求连该样式例外也消除，需要重新发行并审核冻结工具和绑定proposal，不能偷偷换哈希。

## 回归与日志

当前复验命令：`python -m mypy src services`；`python -m ruff check src services scripts tests`；`python -m pytest tests scripts/server_dataset_pack/test_build.py -q`。

原始日志在 `<WORKSPACE>/temp/final-review-20261011/`：`closure-mypy-r0.log`保留首次精确类型暴露的3项上游类型问题，`closure-mypy-r2.log`为最终成功；`closure-ruff-r0.log`保留新增边界异常类型规则告警，`closure-ruff-r1.log`为最终成功；`closure-targeted-r0.log`是测试路径写错导致未运行，不计PASS；`closure-full-pytest.log`记录最新全量结果。`lint-frozen-contract-proof.json`绑定规则集合与冻结脚本字节。新日志不替换首轮结果。

最终全量结果：1272 passed、1 xfailed、11 subtests passed，125.43秒；相比上一轮新增两个Qwen解码边界用例。无前端改动，沿用同次终审的21项前端、lint/build与本地启动证据。
