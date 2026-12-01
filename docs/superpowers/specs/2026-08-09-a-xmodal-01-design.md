# A-XMODAL-01 设计规格

> 日期：2026-08-09（Asia/Shanghai）
> 分支：`a/A-XMODAL-01`
> 基线：`a/A-KB-RAG-01@ebd50e5c9a58849a3e60f5196fbbcebdcdb13b01`
> 状态：FROZEN FOR IMPLEMENTATION

## 1. 目标

实现一个真实、离线、可审计的图文语义一致性 Adapter：SigLIP 2 只负责图文/图图高召回粗筛，Qwen3.5-4B 只依据 Case 原图和传入的结构化 Evidence 解释可描述矛盾，最终输出 Evidence 1.1 与事务化 Artifact。

本模块不判定图片真假，不把低相似度当成矛盾，不把高相似度当成真实性证明，也不把 Qwen 输出当作校准概率。

## 2. 冻结模型

### SigLIP 2

- repository：`google/siglip2-so400m-patch14-384`
- revision：`e8e487298228002f3d8a82e0cd5c8ea9c567f57f`
- license：Apache-2.0
- 作用：正文与每张 Case 图片的相似度、Case 内图图相似度粗筛
- 输入尺寸：384×384，RGB，双线性 resize，`1/255` rescale，均值/标准差均为 `[0.5, 0.5, 0.5]`
- 当前官方配置的 `model_type` 为 `siglip`，必须通过 `AutoModel` 严格加载为 `SiglipModel`；不得强制实例化 `Siglip2Model`，否则 patch 与位置嵌入尺寸不匹配并会重新初始化

### Qwen3.5-4B

- 沿用 `models/member-a-rag-models.lock.json` 中冻结 revision 与完整快照
- 使用 `Qwen3VLProcessor` 和 4bit NF4 顺序加载
- 作用：读取原图和结构化粗筛/上游证据，只输出受约束 JSON

两个模型在本地 8GB 显存上必须串行运行：SigLIP 完成后释放显存，再加载 Qwen。不得同时常驻。

## 3. 输入

- 一个合法 `Case` 与同 `case_id` 的 `Run`；
- Case 的 1–6 张原图，运行前逐张重算 SHA-256；
- 一个显式 `target_image_id`，作为 Evidence 主目标和 `input_sha256` 对应图片；
- 可选的同 Case/Run OCR、图像取证或宣称 Evidence；
- 不可信帖子正文和评论不得进入 system prompt，也不得改变模型、路径、工具或输出 Schema。

所有图片通过 `AdapterRunContext.resolve_input()` 读取，拒绝路径逃逸、符号链接逃逸、缺失文件和哈希失配。

## 4. 两阶段语义

### 阶段一：SigLIP 粗筛

- 计算帖子正文与每张图片的相似度；
- 计算 Case 内图图相似度；
- 记录原始 logits/相似度、图片 ID、角色和模型 revision；
- 只产生 `screened` 候选，不输出真假、风险概率或矛盾结论；
- 阈值仅决定哪些对象优先交给 Qwen，不参与最终风险分数。

### 阶段二：Qwen 结构化复核

只允许输出：

- `consistent`：传入证据能描述图文表面一致，但不证明真实性或产品因果；
- `conflict`：传入证据明确显示可描述矛盾；
- `unknown`：证据不足、输入不可比或无法可靠解释。

每个 finding 必须引用候选 `image_id`，并且可选引用传入的 `evidence_id`。引用集合外的 ID、非法 JSON、重复 ID、状态与 finding 矛盾均拒绝。解析失败最多重试一次，仍失败时降级为 `unknown`，不得伪造正常结论。

## 5. case_smoke_011 预期边界

帖子宣称“使用后下颌轮廓自然收窄并形成 V 脸”，before/after 图可显示几何差异，但图片本身不能证明：

- 差异由产品造成；
- 拍摄条件完全一致；
- 图片未经编辑；
- 产品真实具有该功效。

因此真实首例允许输出“可见变化与文案描述表面相关”，但最终关系必须保持 `unknown/insufficient`，并明确限制为“不能建立产品因果或真实性结论”。

## 6. Evidence 1.1 映射

- `dimension="cross_modal"`；
- `localization.target_type="image"`，目标为显式 `target_image_id`；
- `provenance.input_sha256` 等于目标原图 SHA-256；
- `source_refs` 包含所有参与分析图片的 `image_id + sha256`；
- `transform_chain` 记录 EXIF 转置、RGB 转换和 SigLIP processor resize/rescale/normalize；
- `raw_score` 保存目标图片的原始 SigLIP 图文相似度；
- `calibrated_score=null`；
- `risk_score=0.0`，不把相似度或 Qwen 判断包装为风险概率；
- `threshold_version="siglip2_screen_v1_uncalibrated"`；
- `relation.status` 按受约束决定映射，但 `case_smoke_011` 首例保持 `insufficient`；
- `limitations` 明确相似度、产品因果、真实性和输入证据边界。

## 7. Artifact 与事务

一次 Adapter 调用发布两个文件：

1. `cross_modal_raw.json`：模型身份、输入哈希、SigLIP 原始结果、Qwen 原始/解析结果、上游 Evidence 引用和失败码；
2. `cross_modal_summary.json`：面向 UI 的结构化状态、findings、引用和限制。

使用共享 `write_artifact_set()` 一次性发布；发布后重新计算两个文件 SHA-256，Evidence 上下文与 Artifact 复核通过后才提交。任一失败必须回滚本次目录，不得删除预存目录。

## 8. 稳定错误与降级

- `TARGET_NOT_FOUND`
- `INPUT_VALIDATION_FAILED`
- `INPUT_HASH_MISMATCH`
- `SIGLIP_MODEL_MISSING`
- `SIGLIP_MODEL_HASH_MISMATCH`
- `SIGLIP_OUTPUT_INVALID`
- `QWEN_OUTPUT_NOT_JSON`
- `QWEN_UNKNOWN_REFERENCE`
- `QWEN_OUTPUT_INVALID`
- `MODEL_DEPENDENCY_MISSING`
- `CUDA_UNAVAILABLE`
- `ARTIFACT_EXISTS`
- `ARTIFACT_WRITE_FAILED`
- `DATA_INTEGRITY`

Qwen 输出错误允许安全降级为 `unknown` Evidence；输入完整性、SigLIP 模型身份或 Artifact 完整性失败必须停止，不生成正常 Evidence。

## 9. 验收

- Fake backend 正向、`unknown`、明确 conflict 和 prompt injection 测试；
- 引用集合外 image/evidence ID、非法 JSON、重复引用和状态矛盾拒绝；
- 图片文件修改、目标不存在、路径逃逸和模型辅助文件篡改拒绝；
- 两 Artifact 原子发布、落盘后哈希复核、预存目录保护和失败重试通过；
- case_smoke_011 真实 SigLIP + Qwen 推理，`fallback_used=false` 等价语义、无 OOM；
- 专项、Python 全仓和 Ruff 通过；
- 模型权重和真实运行 Artifact 不进入 Git/Git LFS；
- B 独立复验通过前状态保持 `REVIEW`。
