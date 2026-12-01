# Evidence 1.1 产物与变换链补充设计

> 日期：2026-08-06
> 任务：`A-SCHEMA-01` 补充设计
> 状态：设计已确认，待书面规格审阅
> 适用分支：`a/A-SCHEMA-01`

## 1. 背景与目标

现有 Evidence 1.0 只能用单个 `provenance.artifact_sha256` 表示产物哈希，却没有对应的通用路径；`localization.mask_path` 因而被临时用于 MediaPipe 对齐图。现有 `TransformStep` 也只有自由字符串 `operation` 和可空 `scale`，无法准确记录 IML-ViT 等 Adapter 的 resize、pad、crop、normalize、插值和对齐参数。

本次设计将 Evidence 升级为严格的 1.1 合同，目标是：

1. 用有 ID、有类型、有安全相对路径和哈希的 `artifacts[]` 表示零个或多个落盘产物；
2. 用 Artifact ID 引用主定位掩码，不再把其他产物冒充掩码；
3. 用按 `operation` 区分的强类型联合记录实际发生的图像变换；
4. 冻结 Adapter 的多产物原子发布、哈希复核和失败语义；
5. 为 A 的 Schema 实现和 B 的 Adapter 迁移提供同一份可测试合同。

这项补充服务于赛事要求中的“判断 + 风险/置信度 + 具体证据”和图像证据可追溯性，但不在本轮实现 API、SQLite、React 或模型推理。

## 2. 方案选择

采用方案三：**强类型 `TransformStep` + 多 Artifact 列表 + Artifact ID 引用定位掩码**。

未采用的方案：

- 继续扩展单个 `artifact_path/artifact_sha256`：无法表达一个 Evidence 同时产生对齐图和原始 JSON，也无法稳定扩展热力图、掩码等产物。
- 使用自由结构的 `operation + parameters`：实现快，但核心预处理参数缺失或拼错时无法由 Pydantic 及时拒绝。
- 在 `Localization` 中增加多个具体路径字段：会把产物存储职责耦合进定位语义，且每增加一种产物都需要修改定位模型。

本次为正式集成前的严格迁移，不保留 Evidence 1.0 的 `artifact_sha256`、`mask_path` 或 `operation/scale` 兼容别名。旧 JSON 必须经显式迁移后才能进入新合同；当前不存在需要在线兼容的正式历史 Evidence。

## 3. 版本与公共规则

只有 `Evidence.schema_version` 升级为固定值 `"1.1"`。`Case`、`Run`、`Report` 和 `DatasetManifest` 继续固定为 `"1.0"`，不得因共享枚举被连带升级。

实现时应为 Evidence 使用专属版本类型或 `Literal["1.1"]`。Evidence 1.0 必须拒绝，Evidence 1.1 才能通过。所有模型继续继承严格、冻结的公共基类，拒绝未知字段和原地赋值。

SHA-256 仍统一为原始文件字节的小写 64 位十六进制字符串，不带 `sha256:` 前缀。数值拒绝布尔值、数字字符串、NaN 和正负无穷。

## 4. Artifact 模型

### 4.1 字段

```text
Artifact
├─ artifact_id: NonEmptyStr
├─ kind: ArtifactKind
├─ path: SafeRelativePath
├─ sha256: Sha256
└─ media_type: NonEmptyStr
```

`ArtifactKind` 第一版是闭集：

```text
mask | heatmap | alignment | raw_output | visualization
```

不增加含义不清的 `other`。确需新产物类型时，先更新合同和版本策略。

`Provenance` 修改为：

```text
Provenance
├─ input_sha256: Sha256
├─ artifacts: tuple[Artifact, ...]
└─ source_refs: tuple[SourceReference, ...]
```

`artifacts` 在 JSON 中是必填数组，在 Python 中为不可原地修改的 tuple，允许为空。完全不落盘的纯规则 Evidence 可使用 `artifacts=[]`；正式模型是否必须产生 `raw_output` 不由通用模型根据 `producer.method` 猜测，而由各 Adapter 的专项测试强制。

### 4.2 唯一性和路径语义

同一 Evidence 内：

- `artifact_id` 必须唯一；
- `path` 必须唯一；
- 同一文件不能通过不同 ID 重复登记；
- `path` 必须通过现有 `SafeRelativePath` 校验，拒绝绝对路径、UNC、盘符、冒号和任意 `..` 段；
- `path` 相对于当前 Run 的 `output_root`，不得相对于进程工作目录或 Case 根目录；
- `sha256` 表示 `path` 指向产物文件的原始字节 SHA-256；
- `media_type` 使用具体 MIME 类型，例如 `application/json` 或 `image/png`。

Pydantic 只检查结构、格式、唯一性和对象内引用，不读取文件系统。Adapter、Evidence 接收边界或打包器负责路径落盘校验。

## 5. Localization 的 Artifact 引用

删除 `Localization.mask_path`，增加：

```text
mask_artifact_id: NonEmptyStr | None
```

规则如下：

1. `mask_artifact_id` 可为 `null`；
2. 非空时必须引用当前 Evidence 的 `provenance.artifacts` 中存在的 `artifact_id`；
3. 被引用 Artifact 必须为 `kind="mask"`；
4. `alignment`、`heatmap`、`raw_output` 和 `visualization` 不能作为主定位掩码；
5. 文本和评论定位必须令 `mask_artifact_id=null`；
6. 图片定位可不提供掩码；一个 Evidence 第一版最多指定一个主定位掩码，其他文件仍由 `artifacts[]` 承载。

该跨字段规则在 Evidence 顶层校验器中完成，因为它同时依赖 `localization` 和 `provenance`。

## 6. 强类型 TransformStep

### 6.1 联合类型

`TransformStep` 改为以 `operation` 为判别字段的 discriminated union：

```text
ExifTransposeStep | ColorConvertStep | ResizeStep | PadStep |
CropStep | NormalizeStep | AlignStep | CustomStep
```

第一版固定支持：

```text
exif_transpose | color_convert | resize | pad | crop | normalize | align | custom
```

`transform_chain` 是有序数据流：第一步接收 Adapter 选定的原始输入，后续每一步接收前一步的实际输出。只记录实际执行的变换，不记录计划但未发生的步骤，也不得把参数拼进 `operation` 字符串。

人脸检测、关键点推理、分类和分数计算不是像素/坐标变换，不进入 `transform_chain`。例如 `mediapipe_face_landmarks` 必须移出链；相似变换估计和 warp 合并为一个带完整参数的 `align` 步骤。

### 6.2 公共值对象

```text
ImageSize       = {width: PositiveInt, height: PositiveInt}
Padding         = {top: NonNegativeInt, right: NonNegativeInt,
                   bottom: NonNegativeInt, left: NonNegativeInt}
CropBox         = {left: NonNegativeInt, top: NonNegativeInt,
                   right: PositiveInt, bottom: PositiveInt}
NumericRange    = {min: FiniteFloat, max: FiniteFloat}
```

`CropBox` 使用左闭右开、上闭下开的像素边界，要求 `right > left` 且 `bottom > top`。`NumericRange` 要求 `max > min`。

插值方式使用闭集：

```text
nearest | bilinear | bicubic | area | lanczos
```

填充方式使用闭集：

```text
constant | reflect | replicate
```

### 6.3 各步骤字段和校验

`ExifTransposeStep`：

```text
operation: Literal["exif_transpose"]
orientation: strict int, 1..8
```

记录读取到并实际处理的原始 EXIF orientation。

`ColorConvertStep`：

```text
operation: Literal["color_convert"]
source_mode: NonEmptyStr
target_mode: NonEmptyStr
```

源和目标模式不能相同。

`ResizeStep`：

```text
operation: Literal["resize"]
size: ImageSize
interpolation: Interpolation
keep_aspect_ratio: strict bool
antialias: strict bool | None
```

`size` 是实际输出尺寸，不是仅供计划的目标值；若保持宽高比并配合 pad，resize 和 pad 分为两个顺序步骤。

`PadStep`：

```text
operation: Literal["pad"]
padding: Padding
mode: PaddingMode
fill: tuple[FiniteFloat, ...] | None
```

四边填充量至少一个大于零。`mode="constant"` 时 `fill` 必须是非空数组；`reflect/replicate` 时 `fill` 必须为 `null`。

`CropStep`：

```text
operation: Literal["crop"]
box: CropBox
```

合同校验边界顺序；crop box 是否落在当步输入图像内由 Adapter 在已知实际尺寸时校验。

`NormalizeStep`：

```text
operation: Literal["normalize"]
mean: tuple[FiniteFloat, ...]
std: tuple[FiniteFloat, ...]
input_range: NumericRange
```

`mean/std` 都必须非空、长度相同，且每个 `std > 0`。通道数量与当步输入模式是否一致由 Adapter 测试校验。

`AlignStep`：

```text
operation: Literal["align"]
method: similarity | affine | perspective
source_target_id: NonEmptyStr
reference_target_id: NonEmptyStr
matrix: tuple[FiniteFloat, ...]
output_size: ImageSize
interpolation: Interpolation
border_mode: PaddingMode
border_fill: tuple[FiniteFloat, ...] | None
```

`source_target_id` 明确被 warp 的输入，`reference_target_id` 明确对齐坐标系的参考输入，二者不能相同。`similarity/affine` 的矩阵按行展开为 6 个有限值，`perspective` 为 9 个有限值。`border_mode="constant"` 时 `border_fill` 必须非空，其他模式时必须为 `null`。两个 target ID 必须由 Adapter 的 Case 上下文校验为真实图片；通用 Evidence 模型不访问 Case。

`CustomStep`：

```text
operation: Literal["custom"]
name: NonEmptyStr
parameters: JsonObject
```

`parameters` 只允许 JSON 的 `null/bool/string/finite number/object/array`，拒绝 NaN、无穷、集合、字节和任意 Python 对象。对象递归转换为只读映射，数组递归转换为 tuple，并在 JSON 序列化时还原为标准对象和数组。`name` 不能等于七个核心 operation 名称，已有核心操作不得通过 `custom` 绕过强校验。

## 7. 文件系统、哈希和错误边界

对每个 Artifact，Adapter、Evidence 接收边界或打包器必须：

1. 将 `Artifact.path` 解析在当前 Run 的 `output_root` 下；
2. 除字符串级 `SafeRelativePath` 外，再通过解析后的真实路径拒绝符号链接逃逸；
3. 确认目标是存在的普通文件；
4. 重新读取文件字节并计算 SHA-256；
5. 与 Artifact 登记的 `sha256` 比较。

错误码冻结为：

| 场景 | 错误码 |
|---|---|
| 原始输入文件与 `CaseImage.sha256` 不一致 | `INPUT_HASH_MISMATCH` |
| 产物编码、临时写入或发布失败 | `ARTIFACT_WRITE_FAILED` |
| 正式目标已存在且不允许覆盖 | `ARTIFACT_EXISTS` |
| 落盘产物哈希、大小或清单不一致 | `DATA_INTEGRITY` |

哈希不一致时不得继续产生正常 Evidence。路径和哈希的文件系统验证不是 Pydantic 模型构造时的隐式副作用。

## 8. Adapter 多产物数据流

每条 Evidence 的产物按以下顺序生成和发布：

```text
校验全部原始输入及其 Case 哈希
→ 执行模型或规则
→ 在内存中形成该 Evidence 的全部产物字节
→ 计算每个产物的 SHA-256
→ 构造并校验 Evidence 1.1
→ 写入同一临时产物目录
→ 逐文件重算落盘哈希
→ 全部通过后原子发布正式目录
→ 返回 Evidence
```

任何一个产物失败时：

- 不返回正常 Evidence；
- 不发布半成品正式目录；
- 不静默覆盖已有正式目录；
- 临时失败内容不能被 Report、API 或打包器引用；
- 临时目录由失败处理清理，清理失败只记录诊断，不掩盖原始错误码。

模型原始 JSON Artifact 必须使用确定性字节格式：UTF-8、对象 key 排序、紧凑分隔符、禁止 NaN/Inf，并在文件末尾保留一个换行。测试对最终字节和 SHA-256 断言，不能只比较解析后的对象。

## 9. 完整示例

以下示例包含 Evidence 的全部必填字段，可直接改成测试 fixture。示例哈希仅用于展示格式，不代表真实文件。

### 9.1 MediaPipe 成对 Evidence

```json
{
  "schema_version": "1.1",
  "evidence_id": "EV_001",
  "case_id": "CASE_001",
  "run_id": "RUN_001",
  "dimension": "image_forensics",
  "finding": "before/after 人脸相似变换对齐后的关键点残差偏高",
  "producer": {
    "method": "mediapipe_alignment_v1",
    "model_name": "MediaPipe Face Landmarker",
    "model_revision": "mediapipe==0.10.21:<model-sha256>",
    "role": "geometry_alignment_baseline",
    "preprocess_version": "mediapipe_pair_pipeline_v2"
  },
  "score": {
    "raw_score": 0.03125,
    "calibrated_score": null,
    "risk_score": 0.78,
    "evidence_strength": "medium",
    "input_quality": "acceptable",
    "threshold_version": "mediapipe_geometry_thresholds_v1"
  },
  "provenance": {
    "input_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "artifacts": [
      {
        "artifact_id": "art_alignment",
        "kind": "alignment",
        "path": "artifacts/EV_001/alignment.png",
        "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
        "media_type": "image/png"
      },
      {
        "artifact_id": "art_raw_output",
        "kind": "raw_output",
        "path": "artifacts/EV_001/raw_output.json",
        "sha256": "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd",
        "media_type": "application/json"
      }
    ],
    "source_refs": [
      {
        "target_type": "image",
        "target_id": "img_01",
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      },
      {
        "target_type": "image",
        "target_id": "img_02",
        "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      }
    ]
  },
  "localization": {
    "target_type": "image",
    "target_id": "img_02",
    "coordinate_space": "after_original_image_px",
    "mask_artifact_id": null,
    "text_span": null,
    "comment_ids": [],
    "transform_chain": [
      {
        "operation": "color_convert",
        "source_mode": "RGB",
        "target_mode": "BGR"
      },
      {
        "operation": "align",
        "method": "similarity",
        "source_target_id": "img_01",
        "reference_target_id": "img_02",
        "matrix": [1.0, 0.0, 12.5, 0.0, 1.0, 8.25],
        "output_size": {"width": 1280, "height": 960},
        "interpolation": "bilinear",
        "border_mode": "reflect",
        "border_fill": null
      }
    ]
  },
  "relation": {
    "status": "supports",
    "claim_ids": ["claim_01"]
  },
  "limitations": [
    "几何差异可能受姿态、表情、焦距和裁切影响",
    "risk_score 为规则归一化排序分，未经美妆域概率校准"
  ],
  "created_at": "2026-08-06T10:00:00+08:00"
}
```

MediaPipe 的对齐诊断图是 `alignment`，不是 `mask`，因此 `mask_artifact_id` 为 `null`。人脸关键点推理不出现在变换链中。

### 9.2 IML-ViT 单图 Evidence

```json
{
  "schema_version": "1.1",
  "evidence_id": "EV_002",
  "case_id": "CASE_002",
  "run_id": "RUN_002",
  "dimension": "image_forensics",
  "finding": "模型在面颊区域检测到局部编辑响应",
  "producer": {
    "method": "iml_vit_adapter_v1",
    "model_name": "IML-ViT",
    "model_revision": "<locked-revision>",
    "role": "image_manipulation_localizer",
    "preprocess_version": "iml_vit_preprocess_v1"
  },
  "score": {
    "raw_score": 0.842,
    "calibrated_score": null,
    "risk_score": 0.842,
    "evidence_strength": "high",
    "input_quality": "acceptable",
    "threshold_version": "iml_vit_thresholds_v1"
  },
  "provenance": {
    "input_sha256": "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
    "artifacts": [
      {
        "artifact_id": "art_mask",
        "kind": "mask",
        "path": "artifacts/EV_002/mask.png",
        "sha256": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
        "media_type": "image/png"
      },
      {
        "artifact_id": "art_heatmap",
        "kind": "heatmap",
        "path": "artifacts/EV_002/heatmap.png",
        "sha256": "1111111111111111111111111111111111111111111111111111111111111111",
        "media_type": "image/png"
      },
      {
        "artifact_id": "art_raw_output",
        "kind": "raw_output",
        "path": "artifacts/EV_002/raw_output.json",
        "sha256": "2222222222222222222222222222222222222222222222222222222222222222",
        "media_type": "application/json"
      }
    ],
    "source_refs": []
  },
  "localization": {
    "target_type": "image",
    "target_id": "img_03",
    "coordinate_space": "original_image_px",
    "mask_artifact_id": "art_mask",
    "text_span": null,
    "comment_ids": [],
    "transform_chain": [
      {"operation": "exif_transpose", "orientation": 6},
      {
        "operation": "color_convert",
        "source_mode": "RGBA",
        "target_mode": "RGB"
      },
      {
        "operation": "crop",
        "box": {"left": 16, "top": 8, "right": 1008, "bottom": 744}
      },
      {
        "operation": "resize",
        "size": {"width": 1008, "height": 748},
        "interpolation": "bicubic",
        "keep_aspect_ratio": true,
        "antialias": true
      },
      {
        "operation": "pad",
        "padding": {"top": 130, "right": 8, "bottom": 130, "left": 8},
        "mode": "constant",
        "fill": [0.0, 0.0, 0.0]
      },
      {
        "operation": "normalize",
        "mean": [0.485, 0.456, 0.406],
        "std": [0.229, 0.224, 0.225],
        "input_range": {"min": 0.0, "max": 1.0}
      }
    ]
  },
  "relation": {
    "status": "supports",
    "claim_ids": ["claim_02"]
  },
  "limitations": [
    "热力响应表示模型异常关注区域，不等同于像素级篡改真值",
    "risk_score 尚未完成美妆场景概率校准"
  ],
  "created_at": "2026-08-06T10:05:00+08:00"
}
```

掩码和热力图都可登记，但只有 `kind="mask"` 的 `art_mask` 能作为主定位掩码。`input_sha256` 始终是 `img_03` 原始文件字节哈希，不因 EXIF、crop、resize、pad 或 normalize 改变。

## 10. A/B 分工和迁移边界

### 10.1 A 侧

A 在 `a/A-SCHEMA-01` 中负责：

- 实现 Evidence 1.1 的 Artifact、强类型 TransformStep 和跨字段校验；
- 更新公共导入面和确定性 JSON Schema；
- 更新 A 侧 fixture、引用校验和单元测试；
- 更新仍把 Evidence 1.0 作为当前合同的事实源文档和实施记录；
- 向 B 提供字段、示例、错误语义和迁移验收标准。

A 不修改 B worktree 的 Adapter、模型、权重或数据，也不合并 `main`。

### 10.2 B 侧

B 在自己的分支迁移 Adapter：

- MediaPipe 至少生成一个 `alignment` Artifact 和一个 `raw_output` Artifact；
- 移除 `artifact_sha256`、`mask_path` 和旧 `operation/scale`；
- 从变换链移除模型推理动作，以参数完整的 `align` 表达几何变换；
- IML-ViT 记录实际 pad、crop、normalize、目标尺寸和插值；
- CO-SPY、AIDE 等标量模型除 Evidence `score` 外，保存确定性原始 JSON 并登记为 `raw_output`；
- 在写入后复核每个产物哈希，并保证多产物全成或全败。

B 不需要迁移尚未产生的正式 Evidence 历史结果。

## 11. 测试矩阵

### 11.1 A 侧 Schema 测试

- 八种 TransformStep 各至少一个合法和一个非法样例；
- resize 尺寸、插值和布尔值严格性；
- pad 的非零边界以及 mode/fill 组合；
- crop 半开边界顺序；
- normalize 非空、等长、正 std 和有效输入范围；
- align 的不同矩阵长度、有限值、不同 source/reference ID 和 border fill 组合；
- custom 的 JSON 类型限制、递归不可变性、确定性序列化和 NaN/Inf 拒绝；
- Artifact ID 重复、路径重复、非法 kind、非法哈希和不安全路径拒绝；
- `mask_artifact_id` 不存在或引用非 mask Artifact 时拒绝；
- 文本/评论定位携带 mask 引用时拒绝；
- 多 Artifact 的 JSON 往返、顺序保持和集合不可变性；
- 旧 `artifact_sha256`、`mask_path`、`scale` 和自由 operation 格式拒绝；
- Evidence 1.0 拒绝、Evidence 1.1 通过；其他四类对象仍只接受 1.0；
- Evidence JSON Schema 重复导出字节一致，其他四份 Schema 不发生无关漂移。

### 11.2 B 侧 Adapter 迁移验收

- MediaPipe 产生 `alignment + raw_output` 两个 Artifact，且路径、ID、哈希不同；
- MediaPipe 不再输出 `mask_path`，且不把 alignment 当 mask；
- MediaPipe 变换链不包含人脸检测或关键点推理动作；
- before/after 的 `source_refs` 完整，主目标原图哈希仍等于 `input_sha256`；
- 多产物任一编码、写入或哈希复核失败时不返回正常 Evidence；
- 正式目录已存在时拒绝静默覆盖；
- CO-SPY 和 AIDE 各有原始 JSON Artifact 的确定性字节与哈希测试；
- IML-ViT 的 resize/pad/crop/normalize 实际参数可由 Evidence 还原。

## 12. 非目标

本次不做以下工作：

- 不实现 `A-API-01`、SQLite 或 `A-UI-01`；
- 不修改 B 分支代码，不运行或下载模型权重；
- 不建设独立 Artifact 存储服务；
- 不支持一个 Evidence 指定多个主掩码；
- 不为旧 Evidence 1.0 提供运行时兼容别名；
- 不创建 PR，不合并或改写 `main`；
- 不处理与本次合同无关的 Ruff 基线问题。

## 13. 完成定义

本补充设计只有在以下条件全部满足后才可进入实现计划：

1. 书面规格经用户审阅批准；
2. 字段、枚举、跨字段规则、错误码和 A/B 边界无未决项；
3. MediaPipe 和 IML-ViT 示例都能由设计中的字段完整表达；
4. 测试矩阵覆盖严格迁移和多产物失败路径；
5. 本规格只提交到 `a/A-SCHEMA-01`，未推送、未创建 PR、未合并 `main`。
