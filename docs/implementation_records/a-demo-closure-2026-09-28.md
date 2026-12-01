# A 侧候选主线收口记录（2026-09-28）

## 1. 范围与分支

- 工作分支：`codex/a-demo-closure-20260928`
- 基线：`origin/main@f554bf44f94ca2cc6455b28ceed83fc838fa4dec`
- 本轮范围：`A-RUN-01` 的单人脸前置失败降级、`A-REPORT-01` 的证据跳转和失败原因展示、`A-VAR-TEXT` 的预览级构造器、`A-UI-02` 的普通用户界面重组，以及候选录屏前的只读预跑核验。
- 未执行：PR、合并、真实训练、正式数据准入、赛事发布。提交与推送状态以本轮交付回执为准。

这是一条 A 侧候选主线。仓库中既有 B 审阅分支只作为历史证据来源，本轮没有向这些分支写入，也没有把它们并入本分支。

## 2. A-RUN-01：局部失败不再抹掉整条 Run

本轮为 MediaPipe 子进程增加结构化失败码旁路，并在编排层仅对白名单中的人脸失败进行降级：

- `FACE_COUNT_UNSUPPORTED`：前后图不满足各一张人脸；
- `MEDIAPIPE_RUNNER_FAILED`：人脸子进程超时、无法启动、非零退出或输出无效。

发生上述失败时：

1. 保留已经完成的 OCR 及其他独立模块 Evidence；
2. `mediapipe_face` 写入 `failed` 或 `timed_out`，并保留 `failure_code`；
3. 依赖人脸 Evidence 的 `cross_modal` 写入 `skipped + UPSTREAM_FACE_UNAVAILABLE`；
4. Run 结束为 `partial_failed`，报告把人脸维度写成不可用或部分可用，并把所缺输入、限制和复核建议写清；
5. 失败模块没有经过校验的 Artifact 会被回滚；输入哈希等非白名单错误仍使整条运行失败，不会被吞掉。

当前边界：这里只闭合了人脸前置失败这一条高频演示风险。通用模块重试和所有模块的统一局部失败策略尚未实现，因此 `A-RUN-01` 继续保持 `REVIEW`。

## 3. A-REPORT-01：报告可追溯性修正

- 模块台账显示 `failure_code`；
- 维度摘要中的 Evidence ID 可直接跳到同页对应 Evidence 卡片；
- 缺少跨模态结果时，追问改为核对模型输入与原始输出；
- 人脸证据不可用时，增加“可用于人脸几何核验的单人脸前后图”这一具体缺失项；
- 继续保留“风险排序分不是篡改概率”“unknown/insufficient 不等于正常”等边界。

正式 React 页面已按普通用户阅读顺序重组：先显示结论、三条关键发现和下一步，再显示四维结果；完整 Evidence/Artifact 与预跑模块台账通过原生 `details` 保留。浏览器从预跑列表进入报告后，仍可核对 8 个模块、8 份 Evidence、14 份 Artifact、三类角色建议，并打开 IML Artifact。桌面 1440×900 与 390×844 复验均满足 `scrollWidth=clientWidth`；390px 下展开全部 Evidence 后仍无横向溢出。尚未由另一位人员对修改后的信息层级和文案签字，因此 `A-REPORT-01` 继续保持 `REVIEW`。

## 4. A-VAR-TEXT：预览级确定性变体

新增两个只读源数据、写入指定输出目录的脚本：

- `scripts/build_text_variant_preview.py`
- `scripts/validate_text_variant_preview.py`

当前从 4 个 synthetic smoke Case 构造 9 条预览记录，覆盖 ASCII 标点替换、按句换行、全角数字。每条记录保留父 Case、group、来源许可、源文本哈希、输出文本哈希、字符映射和 span 映射，并强制写入：

- `split=unassigned_preview`
- `formal_admission=false`
- `label_inheritance=not_approved`

候选 Manifest：`/path/to/workspace of loreal\artifacts\a_demo_closure_20260928\text_variant_preview\manifest.jsonl`，SHA-256 为 `e7da19033b42cab7f9e0d9714177811f42d582c8e1f96c4b89e754b7f88840f6`。独立重建校验为 9/9 通过，篡改副本被拒绝为 `SOURCE_OR_TRANSFORM_MISMATCH`。

这 9 条只是规则、映射和审计合同的候选样本，不是 200 条正式变体。正式扩展依赖 B 侧冻结的 `B-DATA-300`、split 和标签继承结论，因此 `A-VAR-TEXT` 更新为 `DOING`。

## 5. 只读预跑与离线演示核验

- 私有回放包 Run：`run_2d366bd28a0a46658edb27521f28fc8c`
- 私有回放包 SHA-256：`31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`
- 独立快照审计：`passed`；审计 JSON SHA-256 为 `138818d762b25e84d7638d714d84c4a892a6e4297f4825f45092373d7596117e`
- 四个预置案例：4/4 通过文件、哈希和图片解码校验；本轮只做预置校验，没有重新执行八模块模型推理。
- 启动器预检：Python 3.11.15、Node 24.18.0、pnpm 11.20.0；8 模块、8 Evidence、14 Artifact，零预检错误和警告。

当前仍缺另一台电脑的独立断网启动；本机已补做本次严格桌面/390×844 正式页面彩排。`A-FALLBACK-01` 与 `A-UI-02` 均保持 `REVIEW`。

## 6. A-UI-02：普通用户界面重组

正式页面没有删除旧版路由、状态或证据字段，只调整默认信息层级：

- 全局侧栏改为桌面顶栏和移动端底部导航，保留案例、预跑历史、数据与方法三个入口及 API 运行档；
- 案例页从用户任务与核验问题开始，保留四个离线预设、Case 元数据、运行档边界、加载/失败/重试和创建分析动作；
- 分析页先用四个用户问题解释进度，Run ID、模块名、模型档、时间、重试、Fallback、Evidence ID 和失败码进入可展开完整台账；
- 报告页先显示结论、风险分非概率边界、关键发现、四维结果与角色行动，完整 8 Evidence、14 Artifact、SHA-256、定位、阈值和局限仍可展开；
- 预跑历史、只读标识、快照 SHA-256、方法页健康状态、合同、数据和适用边界全部保留。

B 对 `eab335001b697e13078d518a81c7bedea44bc581` 的首轮复核发现：消费者摘要曾把 `skipped` 模块显示为绿色“已完成”。整改后，相关模块只要出现 `skipped`，摘要就显示“未执行／上游不可用”并使用非成功样式；新增 `partial_failed + FACE_COUNT_UNSUPPORTED + UPSTREAM_FACE_UNAVAILABLE` 回归，防止技术台账与消费者摘要再次矛盾。

B 已复验 `107fd4af1d58a28b6499185e5df543b803064814`，对本轮 P1 整改及已覆盖回归给出 `PASS`：`skipped` 的消费者摘要与技术台账一致；真实冻结回放保留四个报告维度、8 Evidence、14 Artifact，14 个附件请求均返回 200；证据链接可以展开对应详情；桌面 1440×900 与手机 390×844 均无横向溢出。该 PASS 不覆盖浏览器保存文件流程；当前页面与基线均无专用“复制／整份报告下载”入口，因此不能把这两项写成已验收能力，也不认定为本轮回归。

内容对等矩阵见 `docs/design/a-ui-02-content-parity-matrix-v1.md`。原型保留在 `prototypes/trustlens-consumer-flow-v1.html`，正式实现样式位于 `web/src/consumer.css`。

## 7. A-FUSION-01 的进入条件

在正式评测未闭合前，只准备规则矩阵，不冻结数值：

| 输入状态 | 融合输出 | 必须保留的解释 |
|---|---|---|
| 任一关键维度 `unavailable`，其余无直接高风险证据 | `insufficient` | 缺失维度、上游失败码、所需补充输入 |
| 模块分数冲突且都未校准 | `insufficient` 或人工复核 | 原始 Evidence、各自限制，禁止平均成概率 |
| 有直接可定位的高风险 Evidence，但其他维度未知 | 风险提示并降低充分性 | 具体区域或原文、未知维度、不可外推范围 |
| 多个相关视觉模型一致 | 不做独立概率累加 | 模型相关性、阈值版本、原始 Artifact |
| Evidence 合同或哈希失败 | 不生成正常报告 | 精确失败码和回滚结果 |

冻结 `A-FUSION-01` 前必须取得正式评测的阈值来源、校准集、冲突用例和版本化回归结果。

## 8. 本轮自动化证据

- `pytest tests/api/test_real_analysis.py tests/api/test_int_m2_review_analysis.py`：31 passed；
- 前端测试：19 passed；
- Ruff：本轮 Python 文件通过；
- 前端 lint、production build：通过；
- mypy 全仓仍有 13 个既有错误，位置在本轮未修改的 Adapter/claim 文件；本轮改动文件没有新增 mypy 报错。

## 9. 合并判定

当前尚不建议合并。远端候选已确认不包含浏览器验证使用的 8 张图片，`git diff --check` 与定向 Python/前端门禁均已通过，B 也已关闭本轮界面 P1。进入“请用户决定是否合并”前仍需：

1. 在另一台电脑完成独立断网启动与完整演示链路验证；
2. 明确浏览器保存文件是否属于本阶段必须能力；若属于，需先实现并验收；若不属于，应把当前无专用“复制／整份报告下载”入口写入演示边界；
3. 由用户确认内部候选视频保存目录后，再决定是否把录屏作为本次分支范围。
