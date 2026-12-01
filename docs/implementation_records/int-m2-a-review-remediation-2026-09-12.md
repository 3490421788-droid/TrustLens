# INT-M2 A 审查整改与真实 Run 交接（2026-09-12）

## 结论

A 在 `a/A-REVIEW-INT-M2@21cc0a0430a3252ce75320ea90a3063318a3aaa1`
给出 `CHANGES_REQUESTED`。本轮按既定“除 P2 外”范围关闭仓库发布审计的 P1，制作
不进入 Git 的真实 Run 交接包，并在当前完整集成基线上重新验证。

## P1 整改

`src/demo/repository_audit.py` 的受保护扩展名增加：

- `.task`：覆盖当前 MediaPipe Face Landmarker 运行时模型；
- `.tflite`：覆盖同类移动端/边缘端模型容器，避免相同缺口换扩展名复现。

A 的 `.task` 负向探针现已通过；另增 `.task + .tflite` 回归。模型权重、数据库、
`private_intake` 和真实运行产物继续禁止进入 Git。

## 私有真实 Run 交接

新增 `scripts/build_int_m2_run_handoff.py`。它只接受快照中声明的安全相对 Artifact
路径，逐项验证 SHA-256 和数量，拒绝覆盖既有目标，以原子临时目录生成交接目录，
并创建固定时间戳 ZIP。失败路径清理本次新建输出，绝不复制模型权重。

本轮已从 `run_2d366bd28a0a46658edb27521f28fc8c` 制作：

- 本地私有目录：`/path/to/workspace/private_intake/int_m2_a_handoff_run_2d366bd28a0a46658edb27521f28fc8c_2026-09-12/`
- 本地私有 ZIP：同名 `.zip`；
- 内容：1 份真实快照、14 个快照引用 Artifact、manifest 和 README，共 17 个 ZIP 条目；
- 快照 SHA-256：`31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`；
- ZIP SHA-256：`e106981eaedfd1edbfab25ed557c7d52abe8c981aeb1b058f0c0039527289c8a`；
- ZIP CRC：通过；模型权重：0。

该包被 `.gitignore` 边界隔离，需通过受控的线下/私有通道交给 A；不得提交 Git、
Git LFS 或公开交付。IML-ViT 权重许可尚未批准再分发，因此只保留仓库中既有的来源、
版本、尺寸和 SHA 锁，由 A 按锁自行补齐；`hdbscan==0.8.44` 已在
`requirements-a.txt` 与 `requirements-b.txt` 固定。PP-OCRv6 必须按
`models/member-a-ocr-models.lock.json` 重建干净目录，不能把 Hugging Face `.cache`
混入冻结根目录。

## 验证

- P1 + 发布审计 + 交接构建专项：`8 passed`；
- Python 全仓：`589 passed, 1 xfailed`；唯一 xfail 是按范围明确延期的 P2 未跟踪
  Markdown 目标探针；
- 变更 Python：Ruff、mypy 通过；
- Web：`16 passed`，ESLint 通过，Vite 生产构建通过；
- 真实交接 ZIP：17 个条目、CRC 通过。

正式效果指标继续为 `blocked`。在 A 机补齐 IML-ViT、`hdbscan`、合规 OCR 锁目录，
并通过私有通道取得上述 Run 交接包之前，A 机真实八模块和 UI 彩排仍是外部复验阻塞，
不得用 fixture 或离线 preset 冒充闭环。

## 通用构建器第二轮 P1 整改

A 在 `a/A-REVIEW-INT-M2@5dc09a2c1e73eeffbd96c7d9ffc88b92d09448c9`
确认具体真实 Run ZIP 为 `PASS`，同时指出通用构建器可误装模型文件以及验证后复制前的
竞态。B 已完成以下整改：

- Artifact 只接受 `alignment/mask/raw_output/visualization` 四类 kind，以及与扩展名一致的
  JSON、PNG、JPEG、WebP、SVG MIME；`.task/.tflite/.pt/.pth/.ckpt/.onnx/`
  `.safetensors/.gguf/.pb` 等受保护模型格式在复制前失败关闭。
- `contains_model_weights` 改为由实际 Artifact 路径扫描结果产生；一旦为 true，构建立即
  失败，不再无条件声明 false。
- snapshot 先读取为单一不可变字节串、写入临时冻结目录，再从冻结副本解析；后续不再
  回读可能变化的源 snapshot。
- Artifact 取消“先验源文件、稍后复制”的两阶段流程，改为复制到冻结目录后立即按
  snapshot 的 SHA-256 校验；源在复制窗口被改写会返回
  `FROZEN_ARTIFACT_SHA256_MISMATCH`。
- 打包前再次校验冻结目录；ZIP 写入临时文件后按成员集合、重复项、CRC、Manifest、
  README、snapshot 及每个 Artifact 的大小和 SHA-256 复核；原子发布到最终路径后再复核
  一次。任一不一致都会删除本次目录和 ZIP。

新增模型误装、源复制竞态、冻结副本写 ZIP 前竞态三个负向回归。定向结果
`11 passed, 1 xfailed`，Python 全仓 `592 passed, 1 xfailed`，Ruff 与 mypy 通过；
唯一 xfail 仍是双方明确延期的 P2 Markdown 门禁。用真实 Run 重建的 14 Artifact 包通过
新门禁；已由 A 判定 `PASS` 的原云端 ZIP 不需要重新生成或重传。
