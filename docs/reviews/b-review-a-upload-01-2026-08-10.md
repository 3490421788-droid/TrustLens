# B 独立审阅 A-UPLOAD-01（2026-08-10）

## 审阅结论

**CHANGES_REQUESTED**。

- A 冻结分支：`a/A-UPLOAD-01`
- A 冻结提交：`f1879c8ac173e84a1019e1dd9c1e0b280a1a1229`
- B 审查分支：`b/B-REVIEW-A-UPLOAD-01`
- 审阅范围：ZIP 安全、图片真实格式/像素/EXIF、原始字节哈希闭合、文件集合、数据库与目录联合事务、既有目录保护和 claim 所有权。

当前有 4 个 P1 和 1 个 P2。修复并由 B 定向复验前，`A-UPLOAD-01` 应继续保持 `DOING/REVIEW`，不建议更新为 `DONE`。

## P1-1：敏感 EXIF 只检查顶层 IFD，嵌套 MakerNote/设备序列号可以进入正式目录

### 复现

`services/api/uploads.py:618` 只计算 `set(image.getexif()) & SENSITIVE_EXIF_TAGS`。Pillow 的 `getexif()` 顶层只暴露 Exif IFD 指针 `34665`；MakerNote `37500`、BodySerialNumber `42033`、LensSerialNumber `42037` 等真实字段位于 `get_ifd(ExifTags.IFD.Exif)` 返回的子 IFD 中。

B 探针构造带嵌套 MakerNote 的合法 JPEG。接口返回 `201`，正式文件仍可读出：

```text
Exif IFD / MakerNote(37500) = b"private-maker-note"
```

探针：`tests/api/test_b_upload_review_probes.py:70`。

### 影响

实现记录明确声称拒绝 MakerNote 和设备序列号，但当前门禁可以泄漏相机/镜头身份及厂商私有元数据，`upload_manifest.json` 仍会错误记录 `privacy_check=passed`。

### 验收条件

1. 显式遍历 0th IFD、Exif IFD、GPS IFD 和 Pillow 支持的其他嵌套 IFD；
2. 对无法安全解析、循环、类型异常的 EXIF 结构采取拒绝策略；
3. 增加嵌套 MakerNote、BodySerialNumber、LensSerialNumber 和 GPS 的负向回归；
4. 拒绝时零数据库记录、零正式目录、零暂存残留。

## P1-2：图片哈希和文件集合校验与正式发布之间存在可改写窗口

### 复现

`CaseUploadTransaction.prepare()` 在 `services/api/uploads.py:150-155` 完成图片/哈希/文件集合校验，随后在 `156-158` 写 Manifest 和 claim，`publish()` 在 `185` 直接 rename 整个目录。发布前或发布后没有再次核对文件集合、原始字节 SHA-256 和 Manifest。

B 在 `_write_claim()` 后故障注入改写已验证的 `image.jpg`。接口仍返回 `201`，但正式图片 SHA-256 同时不等于 Case 声明和 Manifest 记录。

探针：`tests/api/test_b_upload_review_probes.py:88`。

### 影响

Case、Manifest 和正式原始文件不再表达同一份输入；后续 Adapter 会以 `INPUT_HASH_MISMATCH` 拒绝，已经提交的 Case 无法分析。该缺口也允许校验后增加额外文件或替换隐私元数据。

### 验收条件

1. 从同一份不可变内存/文件快照生成 Case 校验、图片检查和 Manifest；
2. 在正式 rename 前重算完整文件集合和逐文件 SHA-256；
3. rename 后、数据库 commit 前再从正式目录复核 Case/Manifest/文件三方哈希链；
4. 任一复核失败只清理本事务对象，既有目录不动，修正后可以直接重试；
5. 增加校验后图片改写、额外文件、Manifest 改写和正式落盘后改写回归。

## P1-3：数据库 commit 的不确定结果会形成“有数据库、无文件”

### 复现

`services/api/routes/cases.py:73-92` 假定 `session.commit()` 抛异常就代表数据库未提交，因此无条件 rollback 并删除已发布目录。B 探针让真实 `commit()` 成功后再模拟确认响应丢失：路由随后删除目录，但独立查询仍返回已提交 Case。

```text
GET /api/cases/upload_probe_ambiguous_commit -> 200
data_root/upload_probe_ambiguous_commit      -> missing
```

探针：`tests/api/test_b_upload_review_probes.py:115`。

### 影响

数据库和文件系统的提交点不闭合。数据库驱动、磁盘或进程在 commit 确认阶段异常时，系统可能永久登记一个无法读取图片、无法分析且同 ID 无法重传的 Case。

### 验收条件

1. 冻结可恢复的跨数据库/目录提交状态或 journal，而不是从 `commit()` 是否抛异常直接推断结果；
2. commit 异常后使用独立会话核对数据库中是否存在完全相同的 Case；
3. 已提交则保留并完成正式目录，未提交才按所有权回滚目录；
4. 覆盖 commit 前失败、commit 成功后异常、数据库查询异常及恢复重试；
5. 最终状态只能是“库和文件均成功”或“二者均不存在”。

## P1-4：rollback/finalize 清理失败没有恢复协议，claim 还会被静态接口公开

### 复现

`services/api/uploads.py:200-205` 使用 `shutil.rmtree(..., ignore_errors=True)` 回滚，删除失败不验证、不上报、也不登记恢复状态。B 注入一次正式目录删除失败后，数据库已回滚，但带本事务 claim 的正式目录保留；相同请求重试稳定返回 `CASE_STORAGE_ALREADY_EXISTS`。

`services/api/uploads.py:207-217` 对成功提交后的 claim 删除失败只写 warning，没有后续安全收口。由于整个 `data_root` 挂载在 `/dataset`，遗留的 `.trustlens-upload-claim.json` 可通过 HTTP 直接读取，其中包含 transaction token。

探针：

- `tests/api/test_b_upload_review_probes.py:159`：提交后 claim token 被 `/dataset` 返回；
- `tests/api/test_b_upload_review_probes.py:185`：回滚删除失败留下目录并阻塞重试。

### 影响

- API 报告上传失败，但正式目录仍存在；
- 合法重试被永久阻塞，需要人工判断目录所有权；
- 内部所有权 token 进入公开静态文件面；
- 后续若直接把“存在 claim”解释为活动事务，可能误删已提交 Case，若完全不接管则无法自动恢复。

### 验收条件

1. claim 明确区分 active、committed 和 rollback-pending 状态，并有持久化提交点；
2. 下一请求在模型/数据库写入前，仅凭完整 token、case_id 和提交状态安全收口本事务遗留；
3. 活动 claim 或所有权不匹配时拒绝接管，不删除其他事务目录；
4. 回滚后验证目录确实消失；失败时返回结构化清理错误并保留可恢复记录；
5. claim/journal 放在不可由 `/dataset` 访问的位置，或静态路由显式拒绝内部文件；
6. 覆盖 claim unlink 失败、rmtree 失败、所有权改变、故障解除后重试和最终零内部残留。

## P2：单点和重复分隔符路径别名未按冻结规格拒绝

`services/api/uploads.py:490` 先用 `PurePosixPath` 规范化输入，之后在 `493` 检查 `"." in path.parts`；但 `PurePosixPath("images/./image.jpg")` 已经变成 `images/image.jpg`，所以单点段无法被发现。B 的 ZIP 使用 `images/./image.jpg`，Case 声明 `images/image.jpg`，接口返回 `201`。重复 `/` 有相同问题。

探针：`tests/api/test_b_upload_review_probes.py:140`。

验收条件：在路径对象规范化前拒绝空段、`.` 段和非规范分隔形式，或要求原始值严格等于安全路径的规范序列化；补充 `./case.json`、`images/./x.png`、`images//x.png` 回归。

## 已确认通过

- `../`、绝对路径、盘符、反斜杠、控制字符、尾随点/空格和 Windows 保留设备名拒绝；
- 大小写/Unicode 规范重复、文件/目录冲突、ZIP symlink/特殊文件、加密和不支持压缩方法拒绝；
- 单文件、总展开字节、条目数和压缩比限制有效，实际解压长度和 CRC 错误可拒绝；
- 顶层敏感 EXIF、真实图片格式、扩展名、像素上限、单帧和完整解码检查有效；
- 正常路径的原始字节 SHA-256、Case 与 Manifest 一致；
- 额外文件和空目录拒绝；
- 普通数据库重复 Case、既有目录和 claim 所有权改变保护有效；
- 正常上传、正常回滚和正常 finalize 路径通过。

## 独立门禁

冻结提交原有测试：

```text
上传专项与 OpenAPI：26 passed
API 全部：56 passed
Python 全仓（B 环境）：381 passed
前端 Vitest：9 passed
ESLint：PASS
Vite build：PASS
变更文件 Ruff check/format：PASS
```

B 新增负向探针：

```text
6 passed
```

六项“通过”表示缺口均被稳定复现，不表示实现验收通过。加入探针后的 API 为 `62 passed`，Python 全仓为 `387 passed`。

## 分支边界

- B 只在 `b/B-REVIEW-A-UPLOAD-01` 添加审查报告和独立探针；
- 不修改 `a/A-UPLOAD-01`；
- 不创建 PR；
- 不合并 `main`；
- A 修复后请提供新的完整提交 SHA，B 只针对上述发现做定向复验。

---

## 对 `46f68ea7c9f241cc39615aead3f39b4434769d04` 的定向复验

### 结论

**CHANGES_REQUESTED**。

- A 定向复验提交：`46f68ea7c9f241cc39615aead3f39b4434769d04`
- B 复验分支：`b/B-REVIEW-A-UPLOAD-01`
- 原首轮 4 个 P1 和 1 个 P2：定向复验均已关闭；
- 本轮在同一验收范围内新增发现 2 个 P1；
- `A-UPLOAD-01` 继续保持 `REVIEW`，暂不建议更新为 `DONE`。

### 首轮问题关闭情况

1. **嵌套 EXIF：PASS。** 嵌套 Exif IFD 中的 MakerNote 以 `IMAGE_PRIVACY_METADATA_DETECTED` 拒绝，数据库和正式目录均未生成。
2. **非规范 ZIP 路径：PASS。** `images/./image.jpg` 与 `images//image.jpg` 均在规范化前以 `UPLOAD_PATH_UNSAFE` 拒绝。
3. **发布前后完整文件与哈希复核：PASS。** rename 前和 rename 后分别改写图片时均以 `UPLOAD_INTEGRITY_MISMATCH` 拒绝；数据库和正式目录均未形成成功状态。
4. **commit 成功后异常确认的正常同一事务场景：PASS。** SQLite commit 实际成功后再抛确认异常时，独立会话可确认持久化事实，接口返回 `201`，数据库和图片均保留。
5. **rollback 债务恢复与 claim 隔离：PASS。** 正式目录首次删除失败会保留 `rollback_pending`；故障解除后的相同请求可先收口再成功重试。claim 已迁移到 `data_root` 外，清理失败时 `/dataset` 仍返回 `404`。

复验探针：`tests/api/test_b_upload_review_probes.py`。

### P1-5：claim 状态迁移与删除仍是 check-then-act，可覆盖或删除已更换所有者的 claim

`services/api/uploads.py:970` 的 `_transition_claim()` 先调用 `_claim_matches()`，再以普通 `_write_json()` 覆盖 claim；`services/api/uploads.py:1039` 的 `_remove_owned_claim()` 同样先检查，再单独执行 `unlink()`。检查和修改不是同一个排他、原子操作。

B 在两次操作的检查通过后、实际写入或删除前替换 `transaction_token`：

- 状态迁移仍返回 `True`，外部事务的 claim 被旧事务重新覆盖；
- 删除仍返回 `True`，外部事务的 claim 被旧事务删除。

这违反交接第 6 项“claim token 被替换或所有权丢失时，不得删除其他事务的正式目录或 claim”。当前 token 校验只能覆盖“调用前已经丢失所有权”，不能覆盖“校验与变更之间丢失所有权”。

验收条件：

1. claim 状态变更和删除使用具有 compare-and-swap 语义的原子协议；
2. 操作必须绑定当前 claim 的不可复用身份，而不是只依赖读取后再写/删；
3. 所有权在任意故障注入点发生变化时，旧事务返回稳定所有权错误且保留新所有者 claim/目录；
4. 增加 transition、finalize、rollback 和遗留债务恢复中“检查后所有权切换”的回归测试。

对应探针：

- `test_probe_claim_transition_can_overwrite_replaced_owner`
- `test_probe_claim_remove_can_delete_replaced_owner`

### P1-6：commit 异常确认只检查 `case_id` 存在，会把同 ID 的不同 Case 误认为本事务已提交

`services/api/routes/cases.py:142` 的 `_confirm_case_persisted()` 仅执行 `get_case(..., case_id) is not None`。它没有把独立会话读到的完整 Case 与本次 `transaction.case` 比较。

B 探针模拟：本事务 commit 未生效并回滚后，另一个事务先写入相同 `case_id`、不同 `post.content` 的合法 Case，然后原 commit 路径抛出确认异常。当前接口：

```text
POST /api/cases/upload -> 201，响应为本事务 Case
GET  /api/cases/{id}  -> 200，数据库为另一事务 Case
data_root/{id}/case.json -> 本事务 Case
```

即数据库与已发布 `case.json` 内容不一致，而接口仍报告成功。该结果没有满足首轮 P1-3 已冻结的“独立会话确认数据库中存在完全相同 Case”。

验收条件：

1. commit 异常后的独立确认必须比较完整、规范化的 Case 身份或冻结 payload SHA-256；
2. 仅同 ID、内容不同必须判定为冲突/未知，不得 finalize 为成功；
3. 不得删除或接管另一事务已经确认拥有的对象；
4. 增加“同 ID 同内容”和“同 ID 不同内容”两个定向回归，并冻结返回码与恢复语义。

对应探针：`test_probe_commit_confirmation_accepts_different_case_with_same_id`。

### 独立门禁

```text
A 上传定向专项与 OpenAPI：34 passed
B 定向验收与负向探针：11 passed
API 全部（含 B 探针）：75 passed
Python 全仓（含 B 探针）：400 passed
前端 Vitest：9 passed
Ruff check：PASS
Ruff format：PASS
mypy（A 变更文件隔离检查）：PASS
ESLint：PASS
Vite build：PASS
git diff --check：PASS
```

这里两个新增探针“通过”表示它们稳定证明了当前竞态，不表示实现已经满足验收条件。

### 分支边界

- B 仅在 `b/B-REVIEW-A-UPLOAD-01` 合入 A 的精确复验提交，并修改 B 的审查报告与独立探针；
- 不修改 `a/A-UPLOAD-01`；
- 不创建 PR；
- 不合并 `main`。

---

## 对 `643ee28ec46b5b2242ca8e333ea8497ffd12d3cf` 的最终定向复验

### 结论

**PASS**。

- A 定向复验提交：`643ee28ec46b5b2242ca8e333ea8497ffd12d3cf`
- B 复验分支：`b/B-REVIEW-A-UPLOAD-01`
- 本轮只复验上一轮 P1-5（claim 所有权）和 P1-6（commit 身份确认）；两项均已关闭；
- 首轮已关闭的 4 个 P1 和 1 个 P2 未重新开启。

### 定向验收结果

1. **claim transition：PASS。** 旧 marker 在检查后被替换时，精确 marker rename 失败；旧事务不覆盖新 marker。
2. **remove/finalize：PASS。** marker 删除前所有权切换时，删除操作只移除旧 marker；claim 目录因新 marker 非空而保留，正式目录不受影响。
3. **rollback：PASS。** transition 发生所有权切换时，rollback 返回未完成但不删除新所有者正式目录。
4. **rollback debt 恢复：PASS。** `rollback_pending` 在收口 transition 时发生所有权切换，会返回 `UPLOAD_CLEANUP_PENDING`，保留新 owner marker 和目录。
5. **commit 同 ID 同内容：PASS。** SQLite 实际提交后确认异常时，独立会话比较完整规范化 Case 并确认成功，接口返回 `201`，数据库与正式文件均保留。
6. **commit 同 ID 不同内容：PASS。** 独立会话发现不同 Case 时返回 `409 DATABASE_COMMIT_CONFLICT`；其他事务的数据库记录保留，仅本事务发布文件回滚。

独立复验探针已更新为：`tests/api/test_b_upload_review_probes.py`。

### 独立门禁

```text
A 上传定向专项与 OpenAPI：38 passed
B 最终定向探针：6 passed
API 全部（含 B 探针）：74 passed
Python 全仓（含 B 探针）：399 passed
前端 Vitest：9 passed
Ruff check/format：PASS
mypy（A 变更文件隔离检查）：PASS
ESLint：PASS
Vite build：PASS
git diff --check：PASS
```

### 分支边界

- B 仅在 `b/B-REVIEW-A-UPLOAD-01` 合入 A 的精确复验提交，并更新 B 的审查报告与独立探针；
- 不修改 `a/A-UPLOAD-01`；
- 不创建 PR；
- 不合并 `main`。
