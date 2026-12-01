# 成员 A 2026-08-08 工作日志

> 记录时间：2026-08-08（Asia/Shanghai）
> 当前分支：`integration/INT-M1-REAL-EVIDENCE`
> INT-M1 真实闭环基线提交：`be1ee39f1dd9dc0abc248f5e6fe25d73ae6eedb5`
> 当前结论：A/B 已冻结并实现 INT-M1 真实 OCR + MediaPipe 最小纵向闭环；B 已完成异常清理所有权 P1 的最终定向复验并通过，INT-M1 当前冻结范围已 DONE。未创建 PR，未合并 `main`。

## 今日完成

1. 明确 B 所说的“第二台电脑”就是成员 A 当前使用的电脑，不涉及第三台电脑。
2. 基于 B 冻结提交 `b/B-DATA-60@f455e01e7d7dbfa7e5e64fc1a8a858f646670f07` 建立独立临时检出，未切换或合并 A 产品分支。
3. 完成 GATE-LFS 门禁范围复核：37 个正式 Case/联系表 LFS 文件全部为真实文件，不是指针文本；逐文件 SHA-256 与 LFS OID 全部一致。
4. 在 B 冻结提交上完成完整数据校验和提交包重建：12 个 Case、24 张图片、12 个掩码，0 errors、0 warnings；提交包 12 个样本、61 个文件。
5. 将 B-DATA-00 的 metadata 策略、历史/当前哈希边界和跨机复验记录同步到 A 分支；看板同步关闭 `GATE-LFS`、`B-DATA-00`、`A-SCHEMA-01` 和 `B-FACE-01`。
6. 建立成员 A daily 记录机制，后续每日按同一结构登记分支、提交、验证、边界和下一步。
7. 基于 A `9bd9b51` 和 B `2222a33` 建立 `integration/INT-M1-REAL-EVIDENCE`，完成 PP-OCRv6 与 MediaPipe 独立环境和模型哈希门禁。
8. 实现 FastAPI 真实调度、SQLite Run/Evidence/Report 持久化、统一 Report 和 React 双 Evidence/Artifact/限制展示。
9. 完成真实 HTTP 双模型闭环：同一 Run 生成 2 条真实 Evidence、4 个 Artifact，文件存在性与 SHA-256 复核全部通过。
10. 完成同 Case 二次重试、失败清理、Artifact 哈希异常拒绝和数据库冲突回滚验证。
11. 使用 Chrome headless 检查 1440px 桌面和 500px 紧凑视口，修复窄屏图片、顶栏和长文本横向溢出；复拍后 Case/Report 页面完整显示。
12. 成员 A 在 Chrome 桌面与 F12 手机端完成最终人工验收；新 Run 的双 Evidence、4 个 Artifact、风险语义和响应式布局均通过。
13. 接收 B 独立审查 `b/B-REVIEW-INT-M1@f902a1b5d0d33e6d4aaa05ae92a7991f8a99ce0a`，确认唯一阻塞项为 Windows `case_id` 路径逃逸和递归清理边界。
14. 完成安全 ID、Case/Artifact 根目录约束、symlink/junction 防护和本次事务专属回滚登记；数据库提交后撤销回滚权限。
15. 同步 Case JSON Schema、OpenAPI、前端生成合同，并将完成态模块超时改为实际配置值。
16. 补记真实 OCR 两个 Artifact 的精确 SHA-256，和已记录的 MediaPipe 两个 Artifact 共同形成四项审计基线。
17. 接收 B 第二轮复验 `b/B-REVIEW-INT-M1@37df12b7936435050d8b96487de81e75cb002167`，确认第一轮根目录、链接、数据库回滚、finalize 和 timeout 修复通过，剩余 P1 为 `analyze()` 异常清理未证明目录所有权。
18. 为每个目标 Evidence 目录增加原子 claim；只有持有 claim 且由本次模块实际创建的目录才进入异常清理和数据库回滚集合。
19. 增加发布前失败保留两个预存目录、部分发布只清理新目录、claim 冲突不启动模型三项回归，并禁止 Windows 安全 ID 尾随点。
20. B 基于 `b/B-REVIEW-INT-M1@351bff0e593a2c8751649a04d0c7ef23067fd2db` 完成最终定向复验，四个异常场景、34 项安全专项、291 项 Python 全仓和前端门禁全部通过。

## 验证结果

| 门禁 | 结果 |
|---|---|
| GATE-LFS 门禁范围 | 37/37 文件非指针，SHA-256/OID 37/37 一致 |
| `validate_dataset.py data` | 12 Case、24 图片、12 掩码；0 errors、0 warnings |
| 提交 ZIP | 12 样本、61 文件；SHA-256 `42b0f728e76ef5c586e6e296a6761083f6437d68823a61e3d8d1216e076c96d5` |
| 当前 Manifest | SHA-256 `18bda86c88fbb597f688f1ee57511195deb486af288c40afa0198d887c0040b3` |
| 文档检查 | `git diff --check` 通过 |
| INT-M1 首次真实 Run | `run_eba68572c8ba4647ae2bd86b8f3ed8e5`；2 Evidence；4/4 Artifact 哈希一致 |
| INT-M1 同 Case 重试 | `run_e2a6fa847e6c46f882155144a6754b38`；`completed`；未覆盖旧 Artifact |
| Python 门禁 | P1 安全专项 34 passed；全仓 291 passed；Ruff PASS |
| 前端门禁 | 3 个测试文件、9 passed；lint/build PASS |
| 页面截图 | 1440px 与 500px Case/Report 均非空，真实 Evidence、Artifact 和限制说明可见 |
| A 人工 UI 验收 | Run `run_e8b2a3af1e4e48b683016f6f3f520643`；桌面/F12 手机端通过；4/4 Artifact SHA-256 匹配 |
| 真实 OCR Artifact | overlay `eec93c7f085c6f9c0553120c650d28d5009e13861d9d6063de9b220ebe0f2544`；raw `12bd595d828ab057d731138a147db138aac42934b45a2ae5edc64fc1bc19d9fd` |

## 今日提交

| 提交 | 内容 |
|---|---|
| `f25b26f` | 记录 B-DATA-00 与 GATE-LFS 跨机验证收口 |
| `42b97ab` | 将 A-SCHEMA-01、B-FACE-01 同步为 `DONE` |
| `9bd9b51` | 补充 GATE-LFS 与当日记录后推送 A-OCR 分支 |
| `dc01b4a` | 记录 INT-M1 MediaPipe 冻结环境和真实实跑 |
| `be1ee39` | INT-M1 真实 OCR + MediaPipe 纵向闭环、UI、测试与验收记录 |

## 当前边界

- A-SCHEMA-01、A-API-01、A-UI-01、A-OCR-01、B-FACE-01、B-DATA-00 和 GATE-LFS 当前均为 `DONE`。
- `B-SERVER-01` 仍等待正式服务器账号、共享盘和 GPU 环境验收；本机真实模型结果不替代服务器门禁。
- `INT-EV-01` 已更新为 `DONE`：真实纵向闭环、A 人工 UI 验收及 B 最终定向复验均通过。
- `B-DATA-60` 扩量不属于本轮 INT-M1 范围。
- B-DATA-60 提交中另有 5 个扩展源素材对象不属于本次 37 个正式 Case/LFS 门禁范围，也不进入 12 Case 提交包。
- 当前未创建 PR，未合并或修改 `main`；`.pytest-ocr-*` 为既有未跟踪临时目录，未纳入提交。
- 应用内浏览器运行时初始化失败；已用本机 Chrome headless 完成桌面/紧凑截图，并由成员 A 在常用 Chrome 与 F12 手机端完成补充验收。

## 下一步

1. INT-M1 当前冻结范围已收口；后续工作需双方先冻结新的集成范围，不直接合并任务分支或 `main`。
2. 每日结束前继续写入成员 A daily，记录实际提交 SHA、验证结果和未完成边界。

## A-KB-01 收口补记

- 今日完成：离线知识库来源合同、10 份本地快照、确定性分块脚本和专项测试；
- 文件：`data/kb/source_catalog.jsonl`、`data/kb/sources.jsonl`、`data/kb/chunks.jsonl`、`src/kb/`、`scripts/build_kb.py`；
- 验证：构建输出 `sources=10 chunks=20`；KB 专项测试 `3 passed`；
- 边界：快照用于离线开发；正式演示前必须复核官方 URL 版本/许可并更新哈希；`A-RAG-01` 尚未开始；
- 下一步：双方确认后进入规则检索与 Claim-Evidence 映射设计。

## A-RAG-01 收口补记

- 今日完成：规则 Claim 抽取、离线关键词召回、来源引用和三值状态映射；
- 文件：`src/claims/`、`tests/unit/claims/test_rag.py`、`docs/implementation_records/a-rag-01-2026-08-08.md`；
- 验证：知识库重建 `sources=10 chunks=20`；KB+RAG 专项 `6 passed`；Ruff 通过；
- 边界：当前是无模型的可解释合同层，不宣称已完成 BGE-M3、reranker 或 Qwen；A-KB-01 的两份品牌示例来源仍待正式核验；
- 下一步：将 KB 与 RAG 一起交 B 独立审查，依据审查结果修复后再推送。

## B 复审 P1 修复补记

- B 发现两个 P1：KB Markdown 换行导致来源哈希漂移；Verifier 未闭合 chunk 正文与原始快照；
- 已修复：`.gitattributes` 固定 KB Markdown 为 LF；Verifier 校验来源正文、chunk 字符跨度、正文闭合、边界和唯一 ID；
- 新增篡改 chunk 负向测试；专项测试 `8 passed`，Ruff 通过；
- 已推送：`a/A-KB-RAG-01@cb1eb1da47e1ea4662544e897a5de51175de74de`；
- 下一步：B 基于该精确提交做定向复验，仍不创建 PR、不合并 `main`。

## B 第二轮复审 P1 修复补记

- B 发现重复来源 ID 可覆盖 URL、额外合法子串 Chunk 可改变正式引用集合；
- 已修复：来源 ID 强制唯一；Verifier 使用共用构建函数重新生成完整 Chunk 集合并做全量一致性比较；
- 新增两个集合级负向测试；Ruff 格式化 3 个既有新增文件；
- 验证：专项 `10 passed`、Python 全仓 `301 passed`、Ruff check/format 通过；
- 下一步：推送 A 修复提交，等待 B 最终定向复验。

## A-KB-01 / A-RAG-01 独立复验结果

- B 基于 `b/B-REVIEW-A-KB-RAG-01@adb3cc095c961994d4522eb0e553dc7f4a3c2038` 完成最终定向复验，结论 PASS；
- 门禁：专项 `10 passed`、Python 全仓 `301 passed`、本轮 Ruff check/format 通过；
- B 的 PASS 只证明当前测试快照和离线规则合同完整性，不证明 10 份资料均为精确权威快照；
- `A-KB-01` 恢复为 `DOING`：需替换两份品牌占位来源和机构首页 URL，冻结真实文档；
- `A-RAG-01` 恢复原始完整口径并保持 `DOING`：BGE-M3、reranker、Qwen 尚未实施；
- 删除未经双方确认而新增的 `A-RAG-02`，不得通过拆分任务提前关闭原任务；
- 未创建 PR，未合并 `main`。
