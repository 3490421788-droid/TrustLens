# INT-M2 四案例本机离线保底记录（2026-09-12）

## 结论

本机 `local_fallback` 已完成四个全合成预置 Case 的八模块真实 HTTP 运行。四次 Run 均为
`completed`，每次 8/8 模块、8 条 Evidence、14 个 Artifact、业务 fallback 0；四份
展示安全审计全部为 `passed`。

这里的“离线”指模型、权重、知识库、Case、API 和前端均在本机运行，不依赖互联网或
服务器；四个 Case 是预置输入，不是预计算模型结论。结果不构成产品功效证据，也不能
用于发布准确率、F1 或 Pixel-IoU。

## 实现

- 案例页在 `local_fallback` 档展示四个可选择的合成 Case，并随选择读取实际
  `/dataset/<case_id>/case.json` 和对应图片，不再把单个 `case_smoke_011` 写死在前端。
- 页面明确显示“预置输入不代表已预跑结果”，选中后仍通过当前 API 启动本机实时模型链。
- 新增 `src/demo/offline_presets.py` 和 `scripts/validate_offline_presets.py`。门禁固定四个
  Case，验证 Case 1.0 合同、合成来源披露、before/after 数量、路径边界、图片存在性和
  原始字节 SHA-256。
- 一键启动预检已接入上述门禁；任一预置 Case 缺失、合同无效或图片漂移时，返回
  `OFFLINE_PRESETS_INVALID` 并拒绝启动。
- JSON 命令行输出改为 ASCII 转义，避免 Windows PowerShell/OEM 管道错误解码中文。

## 失败驱动的案例选择

初选包含 `case_smoke_006`（产品标签/数字宣称），但真实 HTTP 运行稳定失败为
`MEDIAPIPE_RUNNER_FAILED`。随后运行全 12 Case 的 MediaPipe 矩阵：12 个结构化结果中
7 个产生 Evidence，5 个以 `FACE_COUNT_UNSUPPORTED` 结束；006 的两张图片检测到 0 张脸。

因此 006 不作为当前“整条八模块链必须完成”的现场预置输入，替换为
`case_smoke_012`（实验室/白大褂临床语境）。诊断报告保存在 Git 忽略目录
`artifacts/offline_preset_mediapipe_matrix_2026-09-12.json`，SHA-256：
`2abf5588f3ce31270fd7d34a7928e4b7ef5450415eb6cd4d79c38e327212e942`。
这次替换不等于掩盖失败：无脸/多人脸 Case 仍需后续把人脸模块建模为可解释的模块级
不适用或部分失败；在该语义冻结前，不把它们列为现场默认四案。

## 四案真实运行

| Case | 风险侧重 | Run | 耗时（ms） | 快照 SHA-256 |
|---|---|---|---:|---|
| `case_smoke_001` | 痘痘消除、磨皮 | `run_a7020233bd7b4faf956c95d305f9abfa` | 267608 | `f4391f4b67455b1b8d37705814d0e0523a6fb5a73774031a3d08f9e6db11ced5` |
| `case_smoke_004` | 光照、曝光与可比性 | `run_9b1dda117ebe4c639bb7f4cefc1b79ec` | 168787 | `57bbd771485c74bd99b91c78fb4689e00add607d1e8d2eddba9f1b7fee2ff9d2` |
| `case_smoke_012` | 临床语境与专业背书 | `run_b2349c42c816463e879209fa52545f23` | 214600 | `5f93a5290ca09c9598ef7f1a6cc37c36d0d7743aabf404cdc19b3cb8ccb8a092` |
| `case_smoke_011` | 下颌几何与图文一致性 | `run_d8c7ec628d5943c3a9901fb4076a031b` | 196159 | `b7ef0aeb4c3bafd55a667c65fe5e8a98280739321753af95436390cc1f142fc1` |

每份快照随后均由 `scripts/audit_demo_snapshot.py` 独立检查：合同引用、Artifact 哈希、
`local_fallback`、8 模块完成、零业务 fallback、零 fixture Evidence、展示隐私和正式指标
阻断七项全部通过。四份原始快照、审计 JSON、模型 Artifact 和运行数据库均保持 Git
忽略，不进入远端仓库。

## 复现

先验证四个预置输入：

```powershell
& '<Python 3.11 路径>' scripts/validate_offline_presets.py
```

启动真实档前，继续执行一键启动器的 Case/模型/OCR 锁预检：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py `
  --env-file configs/int_m2_full.local.env `
  --case data/cases/case_smoke_001/case.json `
  --preflight-only
```

本轮还以 fixture 档实际启动 API/Vite，并从 Vite 代理读取四份 Case JSON 和四张图片，
全部 HTTP 200；自动退出后 18081/5174 均无监听残留。

## 验证边界

- Python 定向：36 passed；全仓：585 passed（文档入库前基线）。
- 前端：15 passed；ESLint 与 TypeScript/Vite production build 通过；预置加载失败会重试加载，
  不会错误启动旧 Case 的分析。
- 四案只证明当前本机冻结配置可运行和产物可审计，不证明检测正确。
- 仍需成员 A 在另一台本地机完成独立断网启动与实际 UI 彩排后，才能把团队级
  `A-FALLBACK-01` 从 REVIEW 关闭为 DONE。

## 远端闭合

- 分支：`integration/INT-M2-UNIFIED`
- 提交：`adc689fb6625e6747818c0cea12ef2e0e0c87986`
- `git ls-remote` 回读与本地 HEAD 完全一致。
- 远端仓库发布审计 8/8 passed；审计 JSON SHA-256：
  `3550e3a8e6aa5c9a9262c73b29fcb8255f0f28a330b7310e4ec6dd1510bf4037`。
- 未创建 PR、未合并 `main`；模型、运行快照、数据库与 Artifact 均未进入 Git。
