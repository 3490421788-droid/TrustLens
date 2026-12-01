# A 最终定向复验 INT-M2（2026-09-12）

## 结论

- 复验基线：`integration/INT-M2-UNIFIED@0903a6daab3c28e647b3d01441886986f34f0e77`
- 总体结论：`CHANGES_REQUESTED`
- 上一轮 `.task` / `.tflite` 发布门禁 P1 已关闭。
- B 提供的真实 Run 交接 ZIP 经 A 独立字节级复验为 `PASS`。
- 通用交接包构建器新发现 2 个 P1，因此 INT-M2 尚不能整体关闭。
- Markdown 未跟踪目标门禁按双方约定继续作为延期 P2，不阻塞本轮整改范围。

## 已通过项目

### 仓库发布审计

`PROTECTED_SUFFIXES` 已加入 `.task` 和 `.tflite`。在精确基线执行带远端复核的发布审计，工作树、分支、upstream、GitHub HEAD、保护材料、文件大小、发布说明与 Markdown 链接共 8/8 项通过。

### 工程回归

- INT-M2 定向：`16 passed, 1 xfailed`；xfail 为明确延期的 P2 Markdown 门禁。
- 前端：`16 passed`；ESLint、TypeScript 与 Vite build 通过。
- Python 全仓：`588 passed, 1 failed, 1 xfailed`。唯一失败为 A 通用环境没有 `hdbscan`，与已声明的 A 机环境缺口一致，不是本轮代码回归。
- A 机仍缺 IML-ViT 专用 Python、源码和冻结 checkpoint，因此没有把 B 的真实八模块运行写成 A 已独立重跑。

### B 提供的真实 Run 交接包

- 文件：`int_m2_a_handoff_run_2d366bd28a0a46658edb27521f28fc8c_2026-09-12.zip`
- 大小：10,835,688 字节
- SHA-256：`e106981eaedfd1edbfab25ed557c7d52abe8c981aeb1b058f0c0039527289c8a`
- ZIP 共 17 个普通文件，CRC 通过；无危险路径、重复成员、符号链接、额外成员或缺失成员。
- 成员严格为 Manifest、snapshot、README 和 14 个 Artifact；不存在模型权重扩展名或可疑模型文件名。
- snapshot SHA-256 为 `31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`，Manifest 中 14 个 Artifact 的大小和 SHA-256 逐项通过。
- Evidence 的 14 条 Artifact 引用与 Manifest 完全一致；12 份 JSON、3 张单帧 PNG 和 timeline SVG 均可解析，SVG 不含脚本或外部引用。
- Pydantic Schema、Case/Run/Evidence/Report 身份及引用通过：同一 Case、同一 Run 下 8 模块、8 Evidence、14 Artifact，模块全部 completed，`fallback_count=0`、`precomputed_count=0`。
- Case before/after 原图 SHA-256 均与冻结字段一致。
- Report 为 `verdict=insufficient`、`evidence_sufficiency=low`、`input_quality=degraded`，没有把未校准排序分表述为造假概率。
- 项目正式快照审计七项全部通过，隐私扫描 0 项，正式效果指标继续为 blocked。
- 原始 ZIP 保留在 A 机 D 盘；临时解压与视觉副本已删除，未进入 Git/Git LFS。

## 新发现的阻塞问题

### P1-1：可以打包模型文件，但 Manifest 固定声明不含权重

`scripts/build_int_m2_run_handoff.py:32-40` 只要求 Artifact 位于 `artifacts/`，没有拒绝 `.task`、`.tflite`、`.pth`、`.pt`、`.onnx`、`.safetensors` 等模型文件；第 133 行却无条件写入 `contains_model_weights=false`。

A 的独立探针让 Evidence 引用一个哈希正确的 `artifacts/model/face_landmarker.task`。构建器返回成功，ZIP 实际包含该文件，但结果仍为：

```json
{"contains_model_weights": false, "packaged_task": true}
```

应在打包前按受保护扩展名和允许的 Artifact 类型 fail closed；布尔字段必须来自实际扫描，不能硬编码。

### P1-2：验证后复制前可改写，构建器仍返回成功

构建器在第 103—110 行验证源 Artifact，到第 123 行才重新读取并复制，复制后未复核临时副本或 ZIP 成员。A 在首次哈希通过后、`copy2()` 前替换源文件，构建器仍返回成功：

```json
{
  "builder_status": "returned_success",
  "manifest_sha": "0682c5f2076f099c34cfdd15a9e063849ed437a49677e6fcc5b4198c76575be5",
  "packaged_sha": "af3d267460c874381fe5b8e6d38b27cff52f9600ce0c3591face1ca178b7f71c",
  "mismatch": true
}
```

应从冻结副本解析 snapshot，并对临时目录和最终 ZIP 成员重新计算大小与 SHA-256；任一不一致必须删除本次输出并返回稳定错误码。

## B 定向复验条件

1. 交接构建器拒绝所有模型/权重文件，且 `contains_model_weights` 由实际扫描得出。
2. snapshot 与 Artifact 使用冻结副本，复制后及最终 ZIP 成员均重新验哈希。
3. 增加上述两个负向回归，重跑交接专项、发布审计、Python 全仓和 Ruff。
4. 具体实物 ZIP 已通过，不需要重新执行八模块模型或重传内容相同的包；只需修复通用构建链。

本轮未创建 PR，未合并 `main`。
