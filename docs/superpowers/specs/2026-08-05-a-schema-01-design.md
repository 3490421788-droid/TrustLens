# A-SCHEMA-01 五类数据合同设计

> Evidence 的产物与变换字段已由
> `docs/superpowers/specs/2026-08-06-evidence-artifacts-transforms-design.md`
> 严格升级为 1.1；本文件对应最初的 1.0 实现基线。

> 日期：2026-08-05
> 任务：`A-SCHEMA-01`
> 状态：已实现，待评审

## 1. 目标

按照 `docs/数据与运行合同.md` 实现 `Case`、`Evidence`、`Report`、`Run`、`DatasetManifest` 五类 Pydantic v2 数据模型，并确定性导出对应 JSON Schema。

本任务只负责数据结构、单对象校验、必要的跨对象引用校验函数和自动化测试。FastAPI、SQLite、React、OCR、模型 Adapter、状态机执行逻辑和文件上传均不在本任务内。

## 2. 事实源与冲突处理

字段名称、字段语义和状态值以 `docs/数据与运行合同.md` 为唯一事实源。`docs/product_scope.md` 用于约束产品语义，`docs/美妆内容联合取证Agent技术路线.md` 用于约束目录和模块边界，`docs/两人团队可落地操作手册.md` 与 `docs/项目执行看板.md` 用于约束验收数量和任务顺序。

本设计自审发现初始 v1.0 尚未展开 `Report.dimensions` 元素和 Run 顶层字段。在尚无正式 Schema 产物和历史数据的前提下，已按用户与 B 同步后的方案补全这两处初始定义，不改变既有字段语义。此后若实现发现合同仍无法表达硬约束，不在代码中私自增加另一套字段；先记录冲突，更新事实源并按变更规则处理版本后再实现。

## 3. 目录设计

```text
src/
├─ __init__.py
└─ schemas/
   ├─ __init__.py
   ├─ common.py
   ├─ case.py
   ├─ evidence.py
   ├─ report.py
   ├─ run.py
   ├─ dataset_manifest.py
   ├─ references.py
   └─ json_schema/
      ├─ case.schema.json
      ├─ evidence.schema.json
      ├─ report.schema.json
      ├─ run.schema.json
      └─ dataset_manifest.schema.json
scripts/
└─ export_json_schemas.py
tests/
└─ unit/
   └─ schemas/
      ├─ test_case.py
      ├─ test_evidence.py
      ├─ test_report.py
      ├─ test_run.py
      ├─ test_dataset_manifest.py
      ├─ test_references.py
      └─ test_json_schema_export.py
```

每个文件只承担一个核心对象的结构和对象内部校验。`common.py` 保存多个对象共同使用的严格基类、枚举、时间、哈希、ID、路径和分数类型。`references.py` 只做需要同时看到多个对象的引用一致性检查。导出的 JSON 文件进入 `src/schemas/json_schema/`，供后续 FastAPI、前端和服务器 Adapter 使用，不从手写副本维护。

## 4. 公共建模规则

所有模型使用同一个 Pydantic 基类，默认拒绝未声明字段，并冻结为不可原地修改的验证快照。字符串去除首尾空白；本应非空的 ID、版本、说明和名称拒绝空字符串。

公共规则如下：

1. `schema_version` 当前只接受 `"1.0"`。
2. 所有时间字段使用带时区的 `datetime`；外部输入只接受含时区 ISO 8601 字符串，应用内部可传入已构造的含时区 `datetime`，无时区时间和 Unix 数字时间戳拒绝。
3. SHA-256 使用 64 位十六进制；带命名空间的账号哈希使用 `sha256:<64位十六进制>`。
4. 风险、原始和校准分数在合同声明为 0—1 时限制在闭区间 `[0, 1]`；`calibrated_score` 允许 `null`。所有数值字段拒绝布尔值和数字字符串，避免 Pydantic 隐式转换改变输入语义。
5. 文件路径只接受安全相对路径，拒绝绝对路径、盘符、UNC 路径和 `..` 路径穿越。
6. 文本跨度满足 `start >= 0` 且 `end > start`。
7. 枚举只用于文档明确给出闭集的字段，例如 Run 状态、运行档位、模块状态、Evidence 关系状态、报告维度、维度状态和风险等级。证据强度与输入质量使用合同示例、产品范围和融合规则共同采用的 `low | medium | high` 与 `acceptable | degraded | unusable`。文档未声明闭集的模型名、方法名、Evidence 维度、来源类型和伪造类型保留为非空字符串，避免代码私自冻结不存在的标准。
8. Pydantic 负责内存数据结构校验；文件存在、图片可解码、掩码尺寸一致和跨数据集 split 泄漏继续由数据校验脚本负责。
9. 模型字段禁止赋值；所有列表语义字段在 Python 中存为 tuple，映射语义字段存为只读映射。外部 JSON、`model_dump(mode="json")` 和 JSON Schema 仍使用标准数组与对象。任何状态或内容更新都必须构造新输入并重新 `model_validate()`，避免赋值校验失败后留下半更新对象。

## 5. 五类对象边界

### 5.1 Case

`Case` 表示一次核验的只读标准化输入，包括帖子正文、1 至 6 张图片、评论和元数据。图片记录 `image_id`、安全相对路径、角色和 SHA-256；评论记录原文、可选时间、可选评分和脱敏账号哈希；缺失业务字段使用 `null`，不自动补造。

对象内部拒绝重复 `image_id` 和重复 `comment_id`。图片数量在 Schema 中固定为 1 至 6 张，与产品范围和现有提交打包脚本一致；图片缺失或无法解码属于 Case 创建失败，不使用零图片 Case 表达模块降级。

### 5.2 Evidence

`Evidence` 表示一个模块产生的一条可追溯证据，必须包含 `evidence_id`、`case_id`、`run_id`、维度、发现描述、生产者、分数、来源、定位、关系、限制和创建时间。

对象内部校验定位结构：文本目标必须给出文字跨度；评论目标必须给出至少一个评论 ID；图片目标必须关联图片 ID，掩码路径存在时必须是安全相对路径。模型原始分数、校准分数、风险贡献、证据强度和输入质量分别保存，不把 `raw_score` 或 `risk_score` 命名为概率。

`Provenance.source_refs` 使用结构化 `SourceReference`，每项包含 `target_type`、`target_id` 和小写 64 位 `sha256`。单图 Evidence 的 `input_sha256` 表示主要目标原始文件字节哈希；EXIF 旋转、RGB 转换、resize、crop、normalize 和对齐只记录在 `transform_chain`；掩码、热力图和对齐图等输出使用 `artifact_sha256`。通用 Schema 不根据模型名称规定输入数量，MediaPipe 的 before/after 完整性由 B 侧 Adapter 保证。

### 5.3 Report

`Report` 表示融合后的结构化报告，包括综合风险、综合排序分、证据充分度、输入质量、融合版本、各维度结果、支持与冲突证据 ID、缺失信息、建议、限制和耗时。

`dimensions` 必须恰好包含 `claim_verification`、`image_forensics`、`review_forensics`、`cross_modal` 四项。每项包含 `dimension`、`status`、可空 `risk_score`、`evidence_ids`、`summary` 和 `limitations`。`completed` 要求有风险分和至少一条 Evidence；`unavailable` 要求风险分为 `null` 且证据列表为空；`insufficient` 允许风险分为 `null`。

对象内部拒绝重复证据 ID，并拒绝同一证据 ID 同时出现在支持列表和冲突列表。各维度内的 Evidence ID 也不得重复。由于 `Report` 本身不内嵌全部 Evidence，是否引用了实际存在且属于同一 `case_id/run_id` 的 Evidence 由 `references.py` 的跨对象校验函数负责。

### 5.4 Run

`Run` 表示一次分析运行及其模块状态，顶层字段固定为 `schema_version`、`run_id`、`case_id`、`status`、`runtime_profile`、`created_at`、可空的 `started_at/finished_at/duration_ms`、`modules`、可空的 `report_id/failure_code`。Run 级状态采用 `queued → validating → parsing → analyzing → fusing → reporting → completed | partial_failed | failed` 中列出的闭集，运行档位采用 `local_fixture | local_fallback | server_standard`。本任务只校验状态值和快照内部一致性，不实现状态迁移执行器。

Run 终态必须有结束时间和耗时；成功或部分失败必须引用报告；整次失败必须提供失败码。终态的 `started_at` 在未产生该事实时允许为 `null`。非终态不得提前填写结束时间、耗时或报告 ID。模块名称不得重复。模块状态采用文档闭集：完成态模块必须有开始、结束时间和耗时；运行中模块不得伪造结束时间；失败或超时模块只强制失败码，未产生的开始、结束时间和耗时允许为 `null`；`output_evidence_ids` 不允许重复。跨对象证据归属由 `references.py` 检查。

### 5.5 DatasetManifest

`DatasetManifest` 表示一个完整案例的数据清单记录，包括来源、许可、原始资产哈希、内容类型、真值标签、伪造类型和步骤、文字跨度、掩码、评论簇、编辑器、`group_id`、split 和数据版本。

对象内部校验安全相对路径、哈希、跨度和字段组合。`split` 使用现有校验脚本已经采用的 `train | validation | test | blind_test`。跨记录的重复素材、文件存在、图片解码、掩码尺寸和 `group_id` 跨 split 泄漏不在单条 Pydantic 模型中访问文件系统，仍由 `scripts/validate_dataset.py` 负责。

## 6. 跨对象引用校验

`references.py` 提供无副作用的纯函数：

```text
validate_evidence_context(case, run, evidence_list)
validate_report_references(report, evidence_list)
validate_run_evidence_references(run, evidence_list)
```

这些函数检查：

- Evidence 的 `case_id/run_id` 与当前 Case/Run 一致；
- Evidence 定位的图片、评论或文字目标能在 Case 中找到；
- 图片 Evidence 的 `input_sha256` 等于主要目标图片的 `CaseImage.sha256`；
- 每个图片 `source_ref` 指向 Case 中存在的图片，且其 `sha256` 与对应 `CaseImage.sha256` 一致；
- Report 引用的每个 Evidence 实际存在并属于同一 Case/Run；
- Run 模块声明的每个输出 Evidence 实际存在并属于该 Run。

函数发现问题时抛出项目自己的引用校验异常，并在错误中给出对象 ID 和缺失引用，供后续 API 转成清楚的错误响应。图片哈希不一致统一使用错误码 `INPUT_HASH_MISMATCH`；对应 Adapter 停止分析且不得生成正常 Evidence。

## 7. JSON Schema 导出

`scripts/export_json_schemas.py` 从五个 Pydantic 顶层模型调用 `model_json_schema()`，使用 UTF-8、稳定缩进和稳定键排序写入五个固定文件。脚本重复运行时输出字节保持一致，并且不写入绝对路径、运行环境或本机用户名。

Pydantic 模型是完整运行时合同的唯一权威实现。JSON Schema 用于字段结构说明、FastAPI OpenAPI 和前端类型生成，不作为脱离 Python 的完整业务验证器；复杂对象内规则和跨对象引用/哈希规则必须由共享 Pydantic 模型及 `references.py` 执行。B Adapter 输出进入后续流程前必须调用对应模型和引用校验。

Python 内部的 tuple 和只读映射只用于保证快照不可原地修改，不改变 JSON 层的数组与对象形状，因此后续 FastAPI、SQLite JSON 快照、前端类型和 B Adapter 的序列化合同无需另设兼容分支。

测试会在临时目录导出一次，与仓库中的五份文件逐字节比较，防止代码和 JSON Schema 漂移。

## 8. 测试策略

采用测试先行，每增加一种行为先看到相应测试因缺少实现而失败，再写最小代码通过。

最低验收覆盖：

- 5 个合法对象样例，每类一个，全部完成 JSON 序列化与反序列化往返；
- 至少 15 个非法对象样例，每类至少三个；
- 无时区时间、非法 SHA-256、绝对路径、路径穿越、越界分数、非法跨度、重复 ID、非法状态和不一致字段组合；
- Report、Run 与 Evidence 的缺失引用、错 Case、错 Run 和错定位目标；
- 图片 Evidence 主要目标哈希匹配、图片 `source_refs` 存在且哈希匹配，以及 `INPUT_HASH_MISMATCH` 拒绝路径；
- 布尔分数、数字字符串分数/评分和 Unix 数字时间戳被严格拒绝；
- 合同字段和嵌套集合不可原地修改，失败的更新不会污染旧快照；
- 失败 Run 和失败/超时 Module 对未产生的时间事实接受 `null`；
- 提交打包复制完成后校验暂存图片哈希，并在 ZIP 关闭后逐 entry 对照内存清单与 Case 图片原始哈希；
- 五份 JSON Schema 可生成、可解析、名称固定且重复生成一致；
- 现有数据校验和打包测试继续通过。

测试只使用临时目录，不访问网络，不下载模型，不依赖 GPU，也不读取团队外部数据盘。

## 9. 完成定义

只有以下检查全部通过，才可以申请将 `A-SCHEMA-01` 从 `TODO` 改为 `REVIEW`：

1. 五个顶层 Pydantic 模型和嵌套模型均已实现；
2. 五份 JSON Schema 由脚本生成且与代码一致；
3. 5 个合法样例和至少 15 个非法样例均有自动化测试；
4. 跨对象引用错误能被清楚拒绝；
5. 全部 Pytest 测试通过；
6. Ruff 格式检查通过；
7. Ruff 静态检查对本任务新增文件无错误；
8. `git diff --check` 通过；
9. 未修改 B 主责目录、模型权重、数据资产或正式融合规则；
10. 未开始 `A-API-01` 或 `A-UI-01`。

审阅修订还要求：图片文件与 `CaseImage.sha256` 不一致时，提交打包必须以 `INPUT_HASH_MISMATCH` 拒绝；结构化图片 `source_refs` 必须能回到 Case 图片并通过哈希校验；JSON Schema 的结构/类型定位必须在合同中明确。

## 10. 后续接口

`A-API-01` 只能导入本任务提供的模型包，不重新声明请求/响应字典。SQLite 存储 JSON 快照时保留 `schema_version`，FastAPI 的 OpenAPI 从 Pydantic 模型生成。

`A-UI-01` 使用本任务导出的 JSON Schema 或由 FastAPI 生成的 OpenAPI 类型，不在前端手写第二套字段语义。B 的 Adapter 也只返回这里定义的 Evidence。
