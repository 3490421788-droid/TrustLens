# A 独立复验 INT-M2 发布与演示就绪度（2026-09-12）

## 结论

- 指定基线：`integration/INT-M2-UNIFIED@ed7b5f1e320e5f05a3a2b1761281486f0bc30576`
- 审查分支：`a/A-REVIEW-INT-M2`
- 总体结论：`CHANGES_REQUESTED`
- 本轮没有修改集成分支、没有使用 fixture 冒充真实模型结果、没有创建 PR、没有合并 `main`。

四组结论：

1. Evidence/Report 工程就绪度与效果门禁：`PASS`。
2. `EvaluationGroundTruth` 合同与指标解锁规则：`PASS`。
3. PP-OCRv6 锁与可复现实链 runner：`PASS_WITH_NOTES`（合同专项通过，但 A 机真实快照/完整八模块预检未通过）。
4. 方法页运行档、数据与效果边界展示：`CHANGES_REQUESTED`（代码测试与构建通过，但真实八模块快照在 A 机不可复跑，现场全流程和彩排计时不能独立签字）。

## 阻塞问题

### P1：仓库发布审计未禁止 MediaPipe `.task` 模型

`src/demo/repository_audit.py` 的 `PROTECTED_SUFFIXES` 未包含 `.task`。MediaPipe `face_landmarker.task` 的冻结大小约为 3.76 MB，也不会触发默认 10 MiB 文件大小门禁。A 的负向探针把 `models/mediapipe/face_landmarker.task` 作为 tracked path 传入，`_find_forbidden_tracked_paths()` 返回空列表。

这会让许可边界尚未确认、按既有合同明确不得提交 Git/Git LFS/交付包的模型文件通过 8/8 发布审计。应至少纳入 `.task`，并按当前实际模型形态复核 `.tflite` 等运行时权重扩展名；修复后增加回归测试。

### 真实八模块与 UI 全流程独立复跑：等待资产闭合

A 按本机 D 盘既有环境运行 `scripts/run_real_http_smoke.py --preflight-only`，预检在模型加载前按预期拒绝，缺失项为：

- `/path/to/trustlens/envs/iml-vit/python.exe`
- `/path/to/trustlens/model_sources/IML-ViT`
- `/path/to/trustlens/model_cache/iml-vit/iml-vit_checkpoint_casiav2_20231014.pth`

此外：

- A 通用 Python 环境缺少 `hdbscan`，全仓唯一失败为 `test_hdbscan_backend_returns_one_label_per_embedding`；
- A 现有 PP-OCRv6 目录不满足冻结 11 文件锁：检测模型缺少 `configuration.json`，检测/识别目录均多出 Hugging Face `.cache` 文件；`verify_ocr_model_snapshot()` 返回 `MODEL_FILE_SET_MISMATCH`；
- B 的 J 盘真实 Run 快照和 14 个 Artifact 在 A 机不可见。

因此本轮不能独立重放“8 模块、8 Evidence、14 Artifact、fallback=0”的真实运行，也不能签署四分钟真实 UI 全流程验收。需要 B 提供可核验的忽略目录快照/Artifact 与 IML-ViT 冻结资产交接方式，或由 A 补齐相同环境后重新执行；不得用 `local_fixture` 替代。

## 非阻塞问题

### P2：Markdown 链接可指向仅本机存在的忽略文件

`_find_broken_markdown_links()` 只检查目标 `resolved.exists()`，未要求目标属于 `git ls-files`。A 的探针创建一个实际存在但不在 `tracked_paths` 中的 `ignored-evidence.md`，扫描仍返回通过。这样的链接在审查机本地正常，在 GitHub 或提交 ZIP 中会失效。

建议对仓库内相对链接要求目标是已跟踪文件（若目标是目录，则要求目录下存在已跟踪成员），并保留当前路径越界检查。

### P2：冻结基线已经漂移

复验期间远端 `integration/INT-M2-UNIFIED` 已从指定的 `ed7b5f1` 前进到 `3a8d80d`，随后又前进到 `adc689fb6625e6747818c0cea12ef2e0e0c87986`。指定历史提交无法再满足 `upstream_snapshot_matches_head` 和 `remote_head_matches_head`；在独立跟踪工作树快进到当前远端 `adc689f` 后，仓库发布审计 8/8 通过。

这证明工具在当前 HEAD 可复现，但不等于 A 已审查 `ed7b5f1..adc689f` 的新增启动器和四案例离线兜底。B 应重新冻结最终待审完整 SHA，避免审查期间继续向同一集成分支追加提交。

### P2：全仓 Ruff format 历史债务

`ruff format --check` 显示 `scripts/build_submission_package.py` 与 `src/demo/submission_audit.py` 需要格式化；Ruff lint 通过。该问题不改变运行语义，但正式发布门禁应统一。

## 已通过项目

- 工程/真值/OCR/runner/快照专项：`58 passed`。
- 提交 ZIP、图片解码、格式伪装、动画、像素与 EXIF 专项：`24 passed`。
- Python 全仓：`575 passed, 1 failed`；唯一失败由 A 环境缺少 `hdbscan` 导致。
- 前端：`12 passed`；ESLint 与 Vite build 通过。
- 当前远端 `adc689f` 的仓库发布审计：8/8 通过。
- 真实提交包负向运行：正式许可未批准时返回 `RELEASE_PERMISSION_NOT_APPROVED`，退出码 1，未产生输出目录或 ZIP。
- 方法页从 `/health` 展示运行档；页面文案保留 synthetic smoke、未校准分数和正式效果指标 `blocked` 边界。
- A 的两个仓库发布负向探针均稳定复现，探针文件 Ruff check/format 通过。

## A 独立探针

文件：`tests/unit/demo/test_a_int_m2_review_probes.py`

1. tracked `.task` 模型必须被发布审计拒绝；当前失败。
2. Markdown 相对链接指向未跟踪但本机存在的文件必须被拒绝；当前失败。

## B 定向整改与再次冻结条件

1. 补齐模型二进制保护扩展名，至少关闭 `.task` 的现实绕过并增加回归。
2. 建议关闭仅本机存在的未跟踪 Markdown 链接缺口。
3. 固定一个不再继续追加提交的 INT-M2 完整 SHA，A 只对该 SHA 复验。
4. 提供 IML-ViT 冻结资产/环境的可复现交接方式，以及可独立核验的真实 Run 快照和 14 个 Artifact；模型权重和真实 Artifact 继续不得进入 Git。
5. A 补齐 OCR 锁目录与 `hdbscan` 后，重跑八模块预检、真实 Case、快照审计和四分钟桌面/390px 移动视口彩排。
6. 正式效果指标继续保持 `blocked`，不得把 synthetic smoke、离线 preset 或 fixture 结果表述为准确率。

在 P1 和真实独立复跑条件闭合前，INT-M2 不应由 A 签署为 `DONE`。
