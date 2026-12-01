# Evidence 1.1 Artifacts and Transforms Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 Evidence 升级为严格的 1.1 合同，以强类型变换链和可引用的多 Artifact 替换 Evidence 1.0 的单哈希、借用掩码路径和弱类型变换。

**Architecture:** 保持五类合同现有模块边界，只在 `common.py` 增加共享闭集枚举，在 `evidence.py` 内聚 Artifact、变换值对象、discriminated union 和对象内交叉校验，在 `references.py` 继续承担需要 Case 上下文的图片 ID 校验。Pydantic 模型仍不访问文件系统；Adapter 的原子写入与落盘哈希复核只在合同和 B 侧验收文档中冻结，不在 A 分支实现 B Adapter。

**Tech Stack:** Python 3.11、Pydantic v2、pytest、Ruff、确定性 JSON Schema 导出。

---

## 文件结构

- Modify `src/schemas/common.py`: Artifact、插值、填充和对齐方法闭集。
- Modify `src/schemas/evidence.py`: Evidence 1.1、Artifact、强类型 TransformStep、递归不可变 JSON 参数和对象内引用校验。
- Modify `src/schemas/references.py`: `AlignStep` 的 source/reference 图片 Case 引用校验。
- Modify `src/schemas/__init__.py`: 向 Adapter 暴露稳定的 Artifact 与 TransformStep 公共导入。
- Modify `tests/unit/schemas/conftest.py`: 将共享 Evidence fixture 严格迁移到 1.1。
- Create `tests/unit/schemas/test_evidence_artifacts.py`: Artifact、掩码引用和版本迁移测试。
- Create `tests/unit/schemas/test_evidence_transforms.py`: 八种变换和 custom 递归不可变测试。
- Modify `tests/unit/schemas/test_evidence.py`: 删除旧 scale/hash/path 断言，保留通用 Evidence 行为。
- Modify `tests/unit/schemas/test_references.py`: 更新字段，并测试 align 图片引用。
- Modify `tests/unit/schemas/test_json_schema_export.py`: 断言 Evidence 1.1 导出结构与其他对象 1.0 边界。
- Regenerate `src/schemas/json_schema/evidence.schema.json`: 由 Pydantic 唯一事实源确定性生成。
- Modify `docs/数据与运行合同.md`: 将当前 Evidence 示例和规则升级为 1.1。
- Modify `docs/美妆内容联合取证Agent技术路线.md`: 更新当前 Evidence 摘要示例。
- Modify `docs/superpowers/specs/2026-08-05-a-schema-01-design.md`: 增加被 2026-08-06 增量规格取代的说明，不改写历史设计正文。
- Modify `docs/implementation_records/a-schema-01-2026-08-05.md`: 追加 Evidence 1.1 补充实施结果和验证证据。

### Task 1: 共享闭集枚举

**Files:**
- Modify: `src/schemas/common.py`
- Modify: `tests/unit/schemas/test_common.py`

- [ ] **Step 1: 为四个新枚举写闭集测试**

在 `test_common.py` 增加：

```python
def test_evidence_1_1_enum_values_are_frozen() -> None:
    assert {item.value for item in ArtifactKind} == {
        "mask", "heatmap", "alignment", "raw_output", "visualization"
    }
    assert {item.value for item in Interpolation} == {
        "nearest", "bilinear", "bicubic", "area", "lanczos"
    }
    assert {item.value for item in PaddingMode} == {
        "constant", "reflect", "replicate"
    }
    assert {item.value for item in AlignmentMethod} == {
        "similarity", "affine", "perspective"
    }
```

- [ ] **Step 2: 运行枚举测试确认导入失败**

Run:

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_common.py -q
```

Expected: FAIL，因为四个枚举尚不能导入。

- [ ] **Step 3: 在 common.py 增加四个闭集枚举**

```python
class ArtifactKind(StrEnum):
    MASK = "mask"
    HEATMAP = "heatmap"
    ALIGNMENT = "alignment"
    RAW_OUTPUT = "raw_output"
    VISUALIZATION = "visualization"


class Interpolation(StrEnum):
    NEAREST = "nearest"
    BILINEAR = "bilinear"
    BICUBIC = "bicubic"
    AREA = "area"
    LANCZOS = "lanczos"


class PaddingMode(StrEnum):
    CONSTANT = "constant"
    REFLECT = "reflect"
    REPLICATE = "replicate"


class AlignmentMethod(StrEnum):
    SIMILARITY = "similarity"
    AFFINE = "affine"
    PERSPECTIVE = "perspective"
```

不要把 `SchemaVersion` 增加为全局 1.1；Evidence 使用专属 Literal，其他四类继续只接受 1.0。

- [ ] **Step 4: 运行测试至绿并提交共享枚举**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_common.py -q
git add -- src/schemas/common.py tests/unit/schemas/test_common.py
git commit -m "feat(schema): define evidence 1.1 enums"
```

### Task 2: 强类型基础变换

**Files:**
- Create: `tests/unit/schemas/test_evidence_transforms.py`
- Modify: `src/schemas/evidence.py`

- [ ] **Step 1: 为七种核心变换写合法和非法参数测试**

使用 `TypeAdapter(TransformStep)` 独立验证，并至少包含这些断言：

```python
TRANSFORM_ADAPTER = TypeAdapter(TransformStep)


@pytest.mark.parametrize(
    "payload",
    [
        {"operation": "exif_transpose", "orientation": 6},
        {
            "operation": "color_convert",
            "source_mode": "RGBA",
            "target_mode": "RGB",
        },
        {
            "operation": "resize",
            "size": {"width": 512, "height": 512},
            "interpolation": "bilinear",
            "keep_aspect_ratio": False,
            "antialias": True,
        },
        {
            "operation": "pad",
            "padding": {"top": 1, "right": 2, "bottom": 3, "left": 4},
            "mode": "constant",
            "fill": [0.0, 0.0, 0.0],
        },
        {
            "operation": "crop",
            "box": {"left": 0, "top": 1, "right": 100, "bottom": 101},
        },
        {
            "operation": "normalize",
            "mean": [0.485, 0.456, 0.406],
            "std": [0.229, 0.224, 0.225],
            "input_range": {"min": 0.0, "max": 1.0},
        },
        {
            "operation": "align",
            "method": "similarity",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 2.0, 0.0, 1.0, 3.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        },
    ],
)
def test_core_transform_accepts_valid_payload(payload: dict[str, object]) -> None:
    assert TRANSFORM_ADAPTER.validate_python(payload).operation == payload["operation"]
```

非法参数矩阵必须覆盖：EXIF 0/9、同色彩模式、零尺寸、全零 pad、错误 fill 组合、反序 crop、等值 NumericRange、mean/std 不等长或 std 非正、align 同 ID、矩阵长度错误和 NaN。

- [ ] **Step 2: 运行新测试，确认导入或行为失败**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence_transforms.py -q
```

Expected: FAIL，因为目标值对象和 `TransformStep` 联合尚未定义。

- [ ] **Step 3: 实现值对象和七种核心步骤**

在 `evidence.py` 增加 `ImageSize`、`Padding`、`CropBox`、`NumericRange`，并使用 `@model_validator(mode="after")` 实现组合约束。步骤字段使用 `Literal`，联合使用 Pydantic discriminator：

```python
CoreTransformStep = Annotated[
    ExifTransposeStep
    | ColorConvertStep
    | ResizeStep
    | PadStep
    | CropStep
    | NormalizeStep
    | AlignStep,
    Field(discriminator="operation"),
]
```

`AlignStep` 根据方法强制矩阵长度：

```python
expected = 9 if self.method is AlignmentMethod.PERSPECTIVE else 6
if len(self.matrix) != expected:
    raise ValueError(f"{self.method.value} alignment requires {expected} matrix values")
```

Pad 和 align 统一使用明确的 constant/fill 校验，不接受非 constant 模式携带无效 fill。

- [ ] **Step 4: 运行变换专项测试至绿**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence_transforms.py -q
```

Expected: 所有核心变换测试 PASS。

- [ ] **Step 5: 提交核心变换**

```powershell
git add -- src/schemas/evidence.py tests/unit/schemas/test_evidence_transforms.py
git commit -m "feat(schema): add typed image transforms"
```

### Task 3: CustomStep 的严格 JSON 和递归不可变性

**Files:**
- Modify: `tests/unit/schemas/test_evidence_transforms.py`
- Modify: `src/schemas/evidence.py`

- [ ] **Step 1: 写 custom 合法、非法、递归不可变和序列化测试**

```python
def test_custom_transform_freezes_nested_json() -> None:
    step = TRANSFORM_ADAPTER.validate_python(
        {
            "operation": "custom",
            "name": "jpeg_roundtrip",
            "parameters": {
                "quality": 90,
                "flags": [True, None],
                "nested": {"mode": "baseline"},
            },
        }
    )

    with pytest.raises(TypeError):
        step.parameters["quality"] = 80
    with pytest.raises(TypeError):
        step.parameters["nested"]["mode"] = "progressive"
    assert step.parameters["flags"] == (True, None)
    assert json.loads(step.model_dump_json())["parameters"]["flags"] == [True, None]
```

参数化拒绝 `float("nan")`、`float("inf")`、`set()`、`bytes`、任意对象和核心名称 `resize`。

- [ ] **Step 2: 运行 custom 测试确认失败**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence_transforms.py -k custom -q
```

Expected: FAIL，因为 CustomStep 尚不存在或嵌套结构仍可修改。

- [ ] **Step 3: 实现严格递归冻结和 JSON 序列化**

在 `evidence.py` 定义只接收精确 JSON 类型的 `_freeze_json_value` 和反向 `_thaw_json_value`。注意 `bool` 必须在 `int` 前判断，所有 float 必须 `math.isfinite`：

```python
def _freeze_json_value(value: object) -> object:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("custom parameters must contain finite JSON numbers")
        return value
    if isinstance(value, dict):
        if not all(isinstance(key, str) and key.strip() for key in value):
            raise ValueError("custom parameter keys must be non-empty strings")
        return MappingProxyType(
            {key: _freeze_json_value(item) for key, item in value.items()}
        )
    if isinstance(value, list):
        return tuple(_freeze_json_value(item) for item in value)
    raise ValueError("custom parameters must contain JSON-compatible values")
```

`CustomStep.parameters` 输入注解保持 `dict[str, object]` 以生成对象 Schema，使用 field validator 冻结、field serializer 解冻；`name` 拒绝七个核心 operation 名称。然后将它加入最终 `TransformStep` discriminator 联合。

- [ ] **Step 4: 运行全部变换测试至绿**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence_transforms.py -q
```

Expected: PASS。

- [ ] **Step 5: 提交 custom 支持**

```powershell
git add -- src/schemas/evidence.py tests/unit/schemas/test_evidence_transforms.py
git commit -m "feat(schema): validate custom transform parameters"
```

### Task 4: Artifact、掩码引用和 Evidence 版本

**Files:**
- Modify: `tests/unit/schemas/conftest.py`
- Create: `tests/unit/schemas/test_evidence_artifacts.py`
- Modify: `tests/unit/schemas/test_evidence.py`
- Modify: `src/schemas/evidence.py`

- [ ] **Step 1: 将共享 fixture 改成目标 1.1 形状**

将 `valid_evidence_data` 的版本、来源和定位片段改为：

```python
"schema_version": "1.1",
"provenance": {
    "input_sha256": "b" * 64,
    "artifacts": [
        {
            "artifact_id": "art_mask",
            "kind": "mask",
            "path": "artifacts/EV_IMG_003/mask.png",
            "sha256": "d" * 64,
            "media_type": "image/png",
        },
        {
            "artifact_id": "art_raw_output",
            "kind": "raw_output",
            "path": "artifacts/EV_IMG_003/raw_output.json",
            "sha256": "e" * 64,
            "media_type": "application/json",
        },
    ],
    "source_refs": [],
},
"localization": {
    "target_type": "image",
    "target_id": "img_02",
    "coordinate_space": "original_image_px",
    "mask_artifact_id": "art_mask",
    "text_span": None,
    "comment_ids": [],
    "transform_chain": [
        {
            "operation": "resize",
            "size": {"width": 512, "height": 512},
            "interpolation": "bilinear",
            "keep_aspect_ratio": False,
            "antialias": True,
        }
    ],
},
```

- [ ] **Step 2: 写 Artifact 和严格迁移失败测试**

测试必须包含：

```python
def test_evidence_rejects_duplicate_artifact_ids(valid_evidence_data):
    duplicate = deepcopy(valid_evidence_data["provenance"]["artifacts"][0])
    duplicate["path"] = "artifacts/EV_IMG_003/second.png"
    valid_evidence_data["provenance"]["artifacts"].append(duplicate)
    with pytest.raises(ValidationError, match="artifact_id"):
        Evidence.model_validate(valid_evidence_data)


def test_evidence_rejects_non_mask_localization_reference(valid_evidence_data):
    valid_evidence_data["localization"]["mask_artifact_id"] = "art_raw_output"
    with pytest.raises(ValidationError, match="kind=mask"):
        Evidence.model_validate(valid_evidence_data)


@pytest.mark.parametrize("legacy_field", ["artifact_sha256", "mask_path"])
def test_evidence_rejects_legacy_fields(valid_evidence_data, legacy_field):
    if legacy_field == "artifact_sha256":
        valid_evidence_data["provenance"][legacy_field] = "f" * 64
    else:
        valid_evidence_data["localization"][legacy_field] = "legacy/mask.png"
    with pytest.raises(ValidationError):
        Evidence.model_validate(valid_evidence_data)
```

另外覆盖重复路径、不安全路径、非法 kind/哈希、缺失 mask ID、文本/评论携带 mask、`artifacts=[]` 的纯规则 Evidence、1.0 拒绝、1.1 通过和 Artifact tuple 不可修改。

- [ ] **Step 3: 运行 Artifact 专项测试确认失败**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence_artifacts.py tests/unit/schemas/test_evidence.py -q
```

Expected: FAIL，因为 Artifact 和 Evidence 1.1 顶层校验尚未完成。

- [ ] **Step 4: 实现 Artifact、Provenance 和 Localization**

```python
class Artifact(StrictModel):
    artifact_id: NonEmptyStr
    kind: ArtifactKind
    path: SafeRelativePath
    sha256: Sha256
    media_type: NonEmptyStr


class Provenance(StrictModel):
    input_sha256: Sha256
    artifacts: tuple[Artifact, ...]
    source_refs: tuple[SourceReference, ...]

    @model_validator(mode="after")
    def validate_unique_references(self) -> Self:
        ensure_unique([item.artifact_id for item in self.artifacts], "artifact_id")
        ensure_unique([item.path for item in self.artifacts], "artifact path")
        ensure_unique(
            [(ref.target_type, ref.target_id) for ref in self.source_refs],
            "source_refs",
        )
        return self
```

`Localization` 删除 `mask_path` 并增加 `mask_artifact_id`；现有 target 类型组合校验同步改名。

- [ ] **Step 5: 在 Evidence 顶层实现版本和 mask Artifact 引用校验**

`schema_version` 使用 `Literal["1.1"]`，顶层 after validator 先检查限制唯一性，再检查 mask ID 是否存在且类型正确：

```python
if self.localization.mask_artifact_id is not None:
    artifacts = {
        artifact.artifact_id: artifact for artifact in self.provenance.artifacts
    }
    mask = artifacts.get(self.localization.mask_artifact_id)
    if mask is None:
        raise ValueError("mask_artifact_id must reference an existing artifact")
    if mask.kind is not ArtifactKind.MASK:
        raise ValueError("mask_artifact_id must reference an artifact with kind=mask")
```

- [ ] **Step 6: 删除 test_evidence.py 中旧字段专属测试并运行 Evidence 测试**

删除 `test_evidence_rejects_numeric_string_transform_scale`、`test_evidence_rejects_invalid_artifact_hash` 和 `test_evidence_rejects_unsafe_mask_path`，其新语义由两个新测试文件覆盖。文本和评论 fixture 更新为 `mask_artifact_id=None`。

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_evidence.py tests/unit/schemas/test_evidence_artifacts.py tests/unit/schemas/test_evidence_transforms.py -q
```

Expected: PASS。

- [ ] **Step 7: 提交 Artifact 和 Evidence 1.1**

```powershell
git add -- src/schemas/evidence.py tests/unit/schemas/conftest.py tests/unit/schemas/test_evidence.py tests/unit/schemas/test_evidence_artifacts.py
git commit -m "feat(schema): add evidence artifact references"
```

### Task 5: Case 上下文引用与公共导入

**Files:**
- Modify: `tests/unit/schemas/test_references.py`
- Modify: `src/schemas/references.py`
- Modify: `src/schemas/__init__.py`

- [ ] **Step 1: 更新旧字段并增加 align 图片引用失败测试**

把评论定位测试中的 `mask_path` 改为 `mask_artifact_id`。增加 source/reference 不存在的参数测试：

```python
@pytest.mark.parametrize("field", ["source_target_id", "reference_target_id"])
def test_evidence_context_rejects_missing_align_image(
    valid_case_data, valid_evidence_data, valid_run_data, field
):
    valid_evidence_data["localization"]["transform_chain"] = [
        {
            "operation": "align",
            "method": "similarity",
            "source_target_id": "img_01",
            "reference_target_id": "img_02",
            "matrix": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0],
            "output_size": {"width": 640, "height": 480},
            "interpolation": "bilinear",
            "border_mode": "reflect",
            "border_fill": None,
        }
    ]
    valid_evidence_data["localization"]["transform_chain"][0][field] = "missing"
    case = Case.model_validate(valid_case_data)
    run = Run.model_validate(valid_run_data)
    evidence = Evidence.model_validate(valid_evidence_data)
    with pytest.raises(ReferenceValidationError, match="missing"):
        validate_evidence_context(case, run, [evidence])
```

- [ ] **Step 2: 运行引用测试确认新增测试失败**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_references.py -q
```

Expected: 新增 align ID 测试 FAIL，现有引用测试不因字段迁移报错。

- [ ] **Step 3: 校验 AlignStep 的 Case 图片引用**

在 `validate_evidence_context` 中遍历 `localization.transform_chain`，仅对 `AlignStep` 检查 `source_target_id/reference_target_id` 是否存在于 `images_by_id`。不要在通用函数中根据 `producer.method` 推断输入数量。

```python
for step in localization.transform_chain:
    if isinstance(step, AlignStep):
        for target_id in (step.source_target_id, step.reference_target_id):
            if target_id not in images_by_id:
                raise ReferenceValidationError(
                    f"evidence {evidence.evidence_id} align references missing image "
                    f"{target_id}"
                )
```

- [ ] **Step 4: 更新公共导入面**

从 `src.schemas` 稳定导出 `Artifact`、`Evidence` 和 `TransformStep`，并保持原五类顶层合同导入不变。

- [ ] **Step 5: 运行所有 Schema 测试至绿并提交**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas -q
git add -- src/schemas/__init__.py src/schemas/references.py tests/unit/schemas/test_references.py
git commit -m "feat(schema): validate alignment image references"
```

Expected: Schema 测试全部 PASS。

### Task 6: JSON Schema 确定性迁移

**Files:**
- Modify: `tests/unit/schemas/test_json_schema_export.py`
- Regenerate: `src/schemas/json_schema/evidence.schema.json`

- [ ] **Step 1: 增加版本隔离与关键定义测试**

```python
def test_schema_versions_are_isolated(tmp_path: Path) -> None:
    export_json_schemas(tmp_path)
    evidence = json.loads((tmp_path / "evidence.schema.json").read_text("utf-8"))
    case = json.loads((tmp_path / "case.schema.json").read_text("utf-8"))
    assert evidence["properties"]["schema_version"]["const"] == "1.1"
    assert case["properties"]["schema_version"]["enum"] == ["1.0"]


def test_evidence_schema_contains_artifacts_and_transform_discriminator(
    tmp_path: Path,
) -> None:
    export_json_schemas(tmp_path)
    payload = json.loads((tmp_path / "evidence.schema.json").read_text("utf-8"))
    encoded = json.dumps(payload, sort_keys=True)
    assert "artifact_sha256" not in encoded
    assert "mask_path" not in encoded
    assert '"artifacts"' in encoded
    assert '"mask_artifact_id"' in encoded
    assert '"discriminator"' in encoded
```

- [ ] **Step 2: 运行导出测试确认 committed Schema 漂移**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_json_schema_export.py -q
```

Expected: `test_committed_schemas_match_fresh_export` FAIL。

- [ ] **Step 3: 重新导出五份 Schema 并证明仅 Evidence 内容变化**

```powershell
$before = Get-FileHash src/schemas/json_schema/case.schema.json,src/schemas/json_schema/report.schema.json,src/schemas/json_schema/run.schema.json,src/schemas/json_schema/dataset_manifest.schema.json -Algorithm SHA256
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' scripts/export_json_schemas.py
$after = Get-FileHash src/schemas/json_schema/case.schema.json,src/schemas/json_schema/report.schema.json,src/schemas/json_schema/run.schema.json,src/schemas/json_schema/dataset_manifest.schema.json -Algorithm SHA256
```

逐路径比较 `$before/$after` 哈希必须相同；`evidence.schema.json` 应变化。

- [ ] **Step 4: 运行导出测试至绿并提交**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider tests/unit/schemas/test_json_schema_export.py -q
git add -- tests/unit/schemas/test_json_schema_export.py src/schemas/json_schema/evidence.schema.json
git commit -m "chore(schema): export evidence 1.1 schema"
```

Expected: PASS，重复导出字节一致。

### Task 7: 当前事实源文档和实施记录迁移

**Files:**
- Modify: `docs/数据与运行合同.md`
- Modify: `docs/美妆内容联合取证Agent技术路线.md`
- Modify: `docs/superpowers/specs/2026-08-05-a-schema-01-design.md`
- Modify: `docs/implementation_records/a-schema-01-2026-08-05.md`

- [ ] **Step 1: 更新当前合同中的 Evidence 示例和规则**

将 `docs/数据与运行合同.md` 和技术路线中的当前 Evidence 示例改为 1.1，使用 `artifacts[]`、`mask_artifact_id` 和强类型 resize。保留 Case、Run、Report、DatasetManifest 的 1.0 示例。

- [ ] **Step 2: 标记历史规格的增量取代关系**

在 2026-08-05 规格开头增加：

```markdown
> Evidence 的产物与变换字段已由
> `docs/superpowers/specs/2026-08-06-evidence-artifacts-transforms-design.md`
> 严格升级为 1.1；本文件对应最初的 1.0 实现基线。
```

不要删除历史记录中的原始测试结果和当时合同描述。

- [ ] **Step 3: 追加实施记录章节**

记录实际提交、测试数量、Evidence Schema SHA-256、其他四份 Schema 未漂移证明、B 迁移边界以及未推送/未合并状态。只能填写本轮实际命令输出，不预填通过数量。

- [ ] **Step 4: 扫描当前事实源的旧字段**

```powershell
rg -n 'artifact_sha256|mask_path|"scale"|schema_version.*1\.0' docs/数据与运行合同.md docs/美妆内容联合取证Agent技术路线.md
```

Expected: 旧字段只允许出现在明确标注的迁移说明中；Evidence 当前示例不得再使用它们。Evidence 为 1.1，其他对象仍为 1.0。

- [ ] **Step 5: 提交文档迁移**

```powershell
git add -- docs/数据与运行合同.md docs/美妆内容联合取证Agent技术路线.md docs/superpowers/specs/2026-08-05-a-schema-01-design.md docs/implementation_records/a-schema-01-2026-08-05.md
git commit -m "docs(schema): publish evidence 1.1 contract"
```

### Task 8: 全量验证和分支收口

**Files:**
- Verify only: all files changed above

- [ ] **Step 1: 运行全部测试**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m pytest -p no:cacheprovider -q
```

Expected: 全部 PASS；记录准确数量和耗时。

- [ ] **Step 2: 运行格式和静态检查**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m ruff format --check src tests scripts/export_json_schemas.py
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m ruff check src tests scripts/export_json_schemas.py
```

Expected: 本任务文件无格式或静态错误；若仓库既有无关错误仍存在，单独列出且不顺手修改。

- [ ] **Step 3: 验证 Schema、旧字段和 Git 差异**

```powershell
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' scripts/export_json_schemas.py
git diff --exit-code -- src/schemas/json_schema
git diff --check
git status --short --branch
```

Expected: 重新导出无差异、`diff --check` 通过、工作区没有遗漏的实现文件。

- [ ] **Step 4: 更新实施记录中的实际门禁结果并提交**

```powershell
git add -- docs/implementation_records/a-schema-01-2026-08-05.md
git commit -m "docs(schema): record evidence 1.1 verification"
```

如果 Step 3 后实施记录已经准确且无变更，则不创建空提交。

- [ ] **Step 5: 核对分支边界**

```powershell
git branch --show-current
git status --short --branch
git log --oneline origin/a/A-SCHEMA-01..HEAD
```

Expected: 当前仍为 `a/A-SCHEMA-01`，只领先该远端 A 分支；不推送、不创建 PR、不合并 `main`。

### Task 9: 项目记忆同步

**Files:**
- Create outside repository only with explicit user authorization: `/path/to/user-home/.codex/memories/extensions/ad_hoc/notes/<timestamp>-trustlens-evidence-1-1.md`

- [ ] **Step 1: 在所有实现和验证完成后写一份小型记忆更新说明**

记录：当前工作目录和分支、Evidence 1.1 的不可逆字段决策、A/B 分工、提交范围、完整测试结果、未推送/未合并状态，以及下一任务仍为 `A-API-01`。不得直接修改 `MEMORY.md`，只能新增 ad-hoc note。

- [ ] **Step 2: 报告 Codex 目录写入**

最终回复必须明确指出创建的记忆更新文件绝对路径，并说明这是根据用户本轮明确授权执行的项目记忆同步。
