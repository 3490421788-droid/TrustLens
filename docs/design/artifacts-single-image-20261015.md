# 附件预览与单图最小兼容修复

基于 `main@fcb550b`，工作分支 `codex/fix-artifacts-single-image`。本轮补齐附件读取、Face 合法跳过回放和单图提交，不改品牌设计、模型权重或共享合同版本。

## 已完成

1. 新增 `GET /api/runs/{run_id}/artifacts/{evidence_id}/{artifact_id}`。先查运行和所属 Evidence，再读取其声明的附件，不接收磁盘路径参数。仅开放配置 `artifact_root` 下 `artifacts/` 内的 PNG、JPEG、WebP、SVG、JSON；阻止目录链接、越界路径和不支持类型，限制单件 32 MiB，核对 SHA-256 和实际内容。响应使用通过校验的同一份字节，禁缓存并限制内容执行。
2. 实时和历史报告复用附件预览，提供加载、失败和重试状态。技术详情可打开原始附件；路径、哈希、坐标与局限保留。没有附件时不生成占位掩码，不把模型响应表述为已确认的篡改区域。
3. 提交页新增单图/前后图选择。单图只上传一个原文件，使用 `role=image` 和安全文件名；原文、评论、阅读关注流程保留。切换模式使旧上传回执失效，避免核验旧材料。前后图模式仍支持补充图片。
4. `RealAnalysisRunner` 对单图选择唯一图片作为目标，不调用或要求 Face 环境与权重；记录 Face 为 `skipped / FACE_PAIR_REQUIRED`，无输出证据、时间或伪造耗时。依赖 Face 的 `cross_modal` 若启用则记录 `skipped / UPSTREAM_FACE_UNAVAILABLE`。OCR 和其他已配置的独立模块照常调度；报告明确缺少前后几何比较，不把单纯“不适用”误当作图片质量差。
5. 历史回放只额外允许没有执行结果、没有回退的 Face 跳过，以及明确依赖它的 cross_modal 跳过。至少保留一个完成模块；失败、超时、回退、其他模块跳过、伪造 Face 输出仍拒绝。冻结包哈希、隐私、引用和附件校验保留，不改写历史冻结文件。

## 验证

- `pytest tests/api`：127 项通过，涵盖上传、分析、Run、Report、Evidence、附件、历史回放与 OpenAPI。
- 前端 Vitest：57 项通过，新增单图原字节/哈希、模式切换回执、实时与历史附件地址、失败重试验证。
- Ruff、Mypy（API 与 replay 范围）、前端 ESLint、TypeScript / Vite 构建、`git diff --check` 通过；修改 UI 文件的 Impeccable 静态扫描无主问题。
- 浏览器在 1440×1000 与 390×844 检查，无横向溢出；单张合成 PNG 上传返回 201，分析返回 200，能打开报告；隔离数据库中的合成掩码经新接口实际加载，`naturalWidth=640`。
- 浏览器使用 `local_fixture`，数据库、输入与附件均在 `scratch/api-single-image-20261015/`。报告和附件注明演示/联调属性；未运行真实模型、训练或私有数据批量回放。这些检查不代表检测效果或所有历史包已逐份验收。

验收截图位于同一 scratch 目录：`single-mobile.png`、`attachment-desktop.png`。OpenAPI 与前端生成类型已同步。已有无关未跟踪文件未处理。

## 尚未完成

分析接口仍在计算完成后返回 Run ID，进度轮询尚非真实异步进度。本轮按约定暂缓，不制造进度数值。纯文本、仅评论及自由问答入口也未扩展。

Git 交付范围仅含本轮代码、测试、API 合同与说明，不包含上传材料、模型权重及无关未跟踪文件。当前本机预览前端为 5173；本轮启动的 18080 API 是隔离固定演示环境。
