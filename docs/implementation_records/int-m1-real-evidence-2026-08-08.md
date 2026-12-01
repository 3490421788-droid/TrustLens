# INT-M1 真实 OCR + 视觉 Evidence 集成记录

## 冻结范围

- 日期：2026-08-08（Asia/Shanghai）
- 集成分支：`integration/INT-M1-REAL-EVIDENCE`
- A 基线：`a/A-OCR-01@9bd9b51ec957e751c7158df25ea5a634a41d9ee3`
- B 基线：`b/B-FACE-01@2222a33d6ab6563822cbec0ead43f3b522fc0f97`
- 本轮目标：一个 Case 内真实 OCR Evidence 与真实视觉 Evidence 汇入同一 Run/Report
- 本轮不包含：fixture/fallback 冒充真实结果、模型训练、批量 60 Case、服务器压测、PR 和 `main` 合并

## 当前集成基线

B 基线提交已经是 A 冻结提交的祖先，因此建立集成分支时工作树已包含双方冻结内容，Git 无需重复生成 merge commit。A/B 任务分支均未移动。

## 真实 OCR 冒烟

- Case：`case_smoke_011`
- 目标图片：`img_after`
- 模型：PP-OCRv6 medium
- Python：`/path/to/miniforge3/envs/trustlens-a-py311/python.exe`
- 模型目录：`/path/to/trustlens/models/paddlex/official_models/PP-OCRv6_medium_det`、`PP-OCRv6_medium_rec`
- Evidence：`EV_INT_M1_OCR`
- 结果：真实模型运行成功，未提取到可用文字；Evidence 明确要求用户提供文本后再分析，不能解释为图片无风险
- Artifact：`ocr_overlay.png`、`ocr_raw_output.json`，均由 Adapter 事务写入并完成落盘哈希复核
- `ocr_overlay.png` SHA-256：`eec93c7f085c6f9c0553120c650d28d5009e13861d9d6063de9b220ebe0f2544`
- `ocr_raw_output.json` SHA-256：`12bd595d828ab057d731138a147db138aac42934b45a2ae5edc64fc1bc19d9fd`
- 运行档：`local_fallback` 仅表示本机正式模型路径，不等同于 `local_fixture`；本次没有使用 fixture 或模型 fallback

## 真实视觉门禁

已按 B 冻结方案建立独立环境 `trustlens-mediapipe`，没有污染 PP-OCR 环境：

- Python：3.11.15
- MediaPipe：0.10.35
- OpenCV：4.10.0.84
- NumPy：2.3.5
- Pillow：12.3.0
- Pydantic：2.13.4
- Task 文件：`/path/to/trustlens/models/mediapipe-face-landmarker/face_landmarker.task`
- 文件大小：3,758,596 bytes
- 模型 SHA-256：`64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`
- 健康检查：`status=ready`、`device=cpu`

真实 `case_smoke_011` before/after 推理已通过：

- Evidence：`EV_INT_M1_FACE_001`
- `risk_score=0.07390911163713876`
- `raw_geometry_score=0.0022172733491141626`
- `relation.status=insufficient`
- `alignment.png` SHA-256：`ad269b6f005e32f648d36fbf0c34b516ffe5ae9b7c6a501068eb282f34c4253e`
- `raw_output.json` SHA-256：`5b91a22b0bd6cc99c99292fa4e81afe8ea708ba020ac1b7bb303ac855c9ad37f`

## 真实纵向闭环

FastAPI 已通过两个独立 Python 解释器调度 PP-OCRv6 和 MediaPipe，两个 Adapter 使用同一个 `case_id` 和 `run_id`。Run、两条 Evidence 和统一 Report 均写入 SQLite；正式模块记录均为 `fallback_used=false`、`is_precomputed=false`。

第一次真实 HTTP 运行：

- Run：`run_eba68572c8ba4647ae2bd86b8f3ed8e5`
- 状态：`completed`，耗时 29,411 ms
- OCR Evidence：`EV_OCR_611ba0805a374151b6994587bbb690b2`
- 视觉 Evidence：`EV_FACE_6b93c8da5c7c4f2f84a5de0b1455d6bf`
- Artifact：4/4 路径存在，4/4 重新计算的 SHA-256 与 Evidence 一致
- Report：引用 2 条 Evidence，`verdict=insufficient`，`risk_score=0.07390911163713876`
- 融合版本：`int_m1_real_evidence_v1`

Report 明确将 MediaPipe 输出描述为人脸关键点与几何对齐证据，不把几何分数解释为经过校准的篡改概率；OCR 没有识别出文字也不等同于图片或文案可信。

同一 Case 第二次真实重试生成 `run_e2a6fa847e6c46f882155144a6754b38`，状态为 `completed`、包含 2 个模块，且没有覆盖第一次运行的 Artifact。测试另行覆盖了 Adapter 失败清理、Artifact 哈希异常拒绝、SQLite 冲突时 Artifact 回滚和修正后重试。

## 验证结果

| 门禁 | 结果 |
|---|---|
| P1 安全专项 | 34 passed |
| Python 全仓 | 291 passed |
| Ruff | `All checks passed` |
| 前端测试 | 3 个测试文件、9 passed |
| 前端 lint | PASS |
| 前端 build | PASS，1,801 modules transformed |
| API 健康检查 | `status=ok`、`profile=local_fallback`、`database=ok` |
| Web 服务 | `http://127.0.0.1:5173` 返回 HTTP 200 |
| 页面截图 | Chrome headless 1440px 桌面与 500px 紧凑视口：Case/Report 均非空，双 Evidence、4 个 Artifact 和限制说明可见 |

应用内浏览器因本机浏览器运行时初始化错误无法连接，随后改用本机 Chrome headless 完成桌面和紧凑视口截图。首次紧凑截图发现横向溢出，已修复图片堆叠、容器宽度和移动端运行档显示；复拍后 Case 与 Report 内容完整、无横向裁切。仍保留成员 A 在常用浏览器中的最终人工验收门禁。

## 成员 A 人工 UI 验收

成员 A 已在 Chrome 中完成桌面与 F12 手机端验收，确认运行页和报告页显示正常：

- Run：`run_e8b2a3af1e4e48b683016f6f3f520643`
- 状态：`completed`，耗时 33,990 ms
- OCR Evidence：`EV_OCR_d5c7ea3244fe425da4ea0149ba4995e6`
- 视觉 Evidence：`EV_FACE_8bf42b9a312f4f39a7f7ae3ea6dd4e06`
- 两个模块：`fallback_used=false`、`is_precomputed=false`
- Report：`verdict=insufficient`，风险分数显示为 7/100，并明确提示不是篡改概率
- Artifact：4/4 文件存在，重新计算的 SHA-256 4/4 与 Evidence 匹配
- 响应式页面：F12 手机端未发现横向裁切、重叠或不可读内容

## B 独立审查与 P1 修复

B 在 `b/B-REVIEW-INT-M1@f902a1b5d0d33e6d4aaa05ae92a7991f8a99ce0a` 完成独立审查，除一个 Windows 路径逃逸 P1 外，其余真实闭环项目均通过。P1 修复范围如下：

- `Case.case_id` 统一采用安全 ID 合同，只允许以字母或数字开头的 1 至 128 位字母、数字、下划线、点和连字符；拒绝正反斜杠、绝对路径、`.` 和 `..`；
- Runner 在启动任一模型子进程前再次校验 `case_id`，并要求解析后的 Case 目录严格位于 `data_root` 内；
- Artifact 命名空间必须严格位于 `artifact_root` 内，Evidence 目录必须严格位于该命名空间内；
- 所有递归清理在执行前重新检查根目录约束，并拒绝符号链接或 Windows junction 重定向；
- 数据库冲突回滚只允许删除本次 `analyze()` 成功登记的 Evidence 目录；数据库提交成功后立即撤销回滚权限，重复回滚不会删除后续或既有目录；
- 完成态 Run 的 `timeout_ms` 改为实际 `real_analysis_timeout_seconds` 配置值，不再固定为 180 秒；
- Case JSON Schema、OpenAPI 和前端生成合同已同步更新。

修复专项覆盖危险 ID、子进程不得启动、Case 目录链接逃逸、未登记目录保留、本次事务目录一次性清理、链接清理目标拒绝和提交成功后的 finalize。

### B 第二轮复验与异常清理所有权修复

B 在 `b/B-REVIEW-INT-M1@37df12b7936435050d8b96487de81e75cb002167` 确认上述安全 ID、根目录约束、链接防护、数据库登记回滚、finalize 和动态 timeout 均已通过，但发现 `analyze()` 内部异常仍会把预先计算的目标目录直接作为清理对象。第二轮修复采用显式所有权机制：

- 每个模块启动前，在目标 Evidence 目录旁原子创建同名 claim；已有正式目录不会获得 claim，也不会获得清理权限；
- 只有成功持有 claim 且随后实际出现的目标目录，才登记为本次调用创建；
- 模块成功或失败后均在 `finally` 中释放 claim；claim 冲突返回稳定的 `ARTIFACT_EXISTS`，不启动模型；
- `analyze()` 异常清理和后续数据库回滚统一只接收本次调用拥有的目录；
- 发布前失败时两个预存目录原字节保持不变；第一模块新建、第二模块遇到预存目录时只清理第一模块的新目录；
- P2 同步收紧：安全 ID 禁止尾随点，避免 Windows 将 `case.`、`case..` 与 `case` 映射到同一物理目录；JSON Schema 与 OpenAPI 已同步。

## 下一步

1. B 已基于第二轮所有权修复提交完成定向复验并通过，见 `b/B-REVIEW-INT-M1@351bff0e593a2c8751649a04d0c7ef23067fd2db`。

## 状态

`INT-M1-REAL-EVIDENCE=DONE`。真实纵向闭环、自动化门禁、A 人工 UI 验收和 B 两轮定向复验均已通过；当前冻结范围无剩余阻塞项。未创建 PR，未合并 `main`。
