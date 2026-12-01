# INT-DEMO-01 预跑真实快照只读回放整改

- 日期：2026-09-13
- 分支：`integration/INT-M2-UNIFIED`
- A 审查来源：`a/A-REVIEW-QUEUE-2026-09-12@bfb82eae3be268d16809c28e320f38cfa2187dfb`
- 状态：本机整改完成，保持 `REVIEW`，等待 A 计时与双视口复验

## 完成内容

1. 新增只读 `VerifiedReplay`：启动时严格校验私有交接目录的 Manifest Schema、精确成员集合、snapshot SHA-256、Case/Run/Report ID、Run/Evidence/Report 合同引用、真实运行档、零 fallback、非 fixture、隐私扫描和全部 Artifact 大小/SHA-256。
2. 每次读取报告或 Artifact 前再次核对源目录。启动后文件被替换、增加、删除或改写时，API 失败关闭并返回稳定 `REPLAY_*` 错误，不返回快照内容或本机路径。
3. Artifact 只允许通过 `run_id + evidence_id + artifact_id` 访问已声明成员，响应带 `no-store`、`nosniff` 与 sandbox CSP；JSON 默认下载，图像允许只读展示。
4. 前端新增“预跑历史”导航和只读报告入口，页面持续显示“预跑真实快照，不是现场推理”，不复用 `demo_fixture` 标识，也不触发推理或写数据库。
5. `run_demo_stack.py` 新增 `--replay-root`。预检会先审计交接目录，失败不启动 API/Web；路径仅通过进程环境传入，不写入 Git。

## 同日二次加固

1. Artifact 不再“先按路径校验、随后按路径重读发送”，而是对最终读取到的字节同时核对大小、SHA-256 和内容，并直接发送这同一份字节；即使文件在最终读取后被替换，响应也不会采用替换后的内容。
2. 只读入口新增内容级失败关闭：JSON 必须可解析且通过隐私扫描；PNG/JPEG/WebP 必须实际解码、格式与声明一致且不超过 4000 万像素；SVG 拒绝 DTD、Entity、脚本、`foreignObject`、事件属性和非片段外链。
3. Evidence 声明的媒体类型必须与受控扩展名一致，交接目录中的符号链接/重解析链接拒绝开放。
4. 四分钟脚本复核发现预跑入口会直接进入报告、却要求展示分析页模块台账。现已抽取复用 `RunLedger`，在只读报告顶部展示冻结 Run 的 Case/运行档/耗时，以及每个模块的模型档、起止时间、重试、Fallback、Evidence ID 和耗时；不查询现场数据库，也不触发轮询或推理。
5. 390px 实看首次发现长模型指纹和时间字段局部叠压；补齐列内最小宽度与任意位置换行后复测，8 个模块详情均无内部横向溢出。

## 负向与实物验证

- API 专项 `11 passed`：除重复只读、未知 Artifact、运行中篡改、snapshot/隐私/额外成员拒绝外，新增最终读取后替换、损坏 JSON、Artifact 隐私、主动 SVG 和伪装 PNG 的负向探针。
- 回放/启动器专项合计 `11 passed`；OpenAPI/入口相关合计 `43 passed`。
- 前端 `18 passed`，ESLint 和 TypeScript/Vite production build 通过。
- Python 首次全仓回归在同步 OpenAPI 前为 `605 passed, 1 xfailed`，两个失败均为预期的 OpenAPI 快照更新；更新并重新生成前端类型后为 `607 passed, 1 xfailed`。二次内容/竞态加固后最终全量为 `612 passed, 1 xfailed`，全仓 Ruff 通过。
- A 已审核通过的真实目录实际预检通过：Run `run_2d366bd28a0a46658edb27521f28fc8c`，8 模块、8 Evidence、14 Artifact，snapshot SHA-256 `31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`。
- 使用该真实目录短启动 API `127.0.0.1:18080` 与 Vite `127.0.0.1:5174` 成功达到 ready，2 秒后由 supervisor 自动清理。
- B 侧使用真实目录完成桌面 1280×720 与移动端 390×844 浏览器复验：两页均无页面横向溢出，标签持续显示，14 个 Artifact 链接齐全，控制台 0 error/0 warning。新增台账后复测为 8 个模块行、内部溢出 0；移动端截图位于 Git 忽略的 `output/playwright/`。该结果不替代 A 的正式独立复验。

## 边界

- 私有交接目录与 ZIP 继续位于 `/path/to/workspace/private_intake/` 并已通过 Google Drive 私有渠道交付，不进入 Git/Git LFS。
- 这是只读 viewer，不执行导入，因此不存在半成品数据库写入或重复导入覆盖；相同快照重复读取是确定性的，身份冲突和源变化均失败关闭。
- `B-STRESS-01` 的 A 结论为 `PASS_WITH_NOTES`，备注仅是双方已延期的 P2 逐轮延迟/指纹明细，不纳入本轮。
- 正式准确率、F1、Pixel IoU 和真实域泛化仍为 `blocked`。
