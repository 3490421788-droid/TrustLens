# TrustLens 模型清单与合规门禁

> 状态说明：本表是工程门禁，不等于已批准打包。只有代码许可证、权重许可证、底座/训练数据限制、revision、下载地址和哈希全部冻结后，状态才能改为 `approved`。

| 模型 | 角色 | 当前状态 | 代码许可 | 权重/数据许可 | 冻结版本与哈希 | 交付决定 |
|---|---|---|---|---|---|---|
| Qwen3.5-9B | `server_standard` Agent | candidate | Apache-2.0（待版本快照） | 待逐项冻结 | 未冻结 | 服务器实测通过后批准 |
| Qwen3.5-4B | `local_fallback` Agent | candidate | Apache-2.0（模型卡快照已锁定） | 模型卡为 Apache-2.0；训练数据限制仍需决赛前复核 | revision 与 12 个文件 SHA-256 已冻结，见 `models/member-a-rag-models.lock.json` | 本机 RAG 与跨模态真实运行通过；第二台电脑及训练数据复核前不改为 approved |
| MiniCPM-V 4.6 1.3B | 本地极低配兜底 | candidate | Apache-2.0（待版本快照） | 待逐项冻结 | 未冻结 | 本地保底实测通过后批准 |
| Qwen3-VL-8B | 兼容备选 | candidate | Apache-2.0（待版本快照） | 待逐项冻结 | 未冻结 | 仅兼容回退 |
| PP-OCRv6 | OCR | candidate | Apache-2.0（模型卡快照内声明） | 官方模型卡声明 Apache-2.0；训练数据限制仍需决赛前复核 | 检测/识别共 11 个文件的大小与 SHA-256 已冻结，见 `models/member-a-ocr-models.lock.json` | 本地真实 HTTP 联跑通过；训练数据及最终再分发条款复核前不改为 approved |
| PaddleOCR-VL | 复杂长图 OCR | optional | 待冻结 | 待冻结 | 未冻结 | 非 MVP 必需 |
| MediaPipe Face Landmarker | 人脸检测、关键点和 before/after 几何对齐 | candidate | Apache-2.0（`mediapipe==0.10.35`） | Task 模型文件未单独声明权重许可，暂不再分发 | `float16/latest` 下载快照与 SHA-256 已锁定，见 `models/member-b-models.lock.json` | before/after 双图本地20次运行零失败，见 `docs/environment_records/member-b-model-stability-2026-08-05.md`；不做身份识别，许可补齐前不改为 approved |
| IML-ViT | 局部篡改定位基线 | candidate | MIT，代码 commit 已锁定 | 官方 Drive checkpoint 未单独声明权重/训练数据许可，暂不再分发 | CASIAv2 checkpoint、代码 commit 与 SHA-256 已锁定，见 `models/member-b-models.lock.json` | RTX 4060 严格加载及1024像素掩码20次运行零失败，见本地稳定性记录；许可补齐前不改为 approved |
| CO-SPY | 全图 AIGC 支路 | candidate | MIT，代码 commit 已锁定 | 官方仓库指定的权重模型卡为 MIT；CLIP 底座模型卡未声明权重许可；原训练数据许可仍需逐项追溯 | 代码/权重/CLIP revision 和 7 个文件 SHA-256 已锁定，见 `models/member-b-models.lock.json` | ProGAN 完整融合链本地20次零失败、300张预览变体零失败；JPEG/模拟截图原生分数高漂移，必须做压缩域校准与输入质量门禁；许可补齐前不改为 approved |
| AIDE | 全图 AIGC 支路 | candidate | MIT，代码 commit 已锁定 | checkpoint 未单独声明权重许可；Chameleon 数据仅限学术研究且禁止商业使用 | ProGAN checkpoint、代码 commit、独立运行环境与 SHA-256 已锁定，见 `models/member-b-models.lock.json` | RTX 4060 before/after 各20次零失败；300张预览变体零失败但 JPEG/缩放原生分数高漂移，必须多证据融合并完成压缩域/美妆域校准；不打包 Chameleon，许可补齐前不改为 approved |
| MacBERT-base | 中文宣称固定标签分类 | candidate | 官方代码仓库 Apache-2.0，commit 已锁定 | A `f339bf4…` 已批准固定底座内部 `supervised_claim_type_training_smoke` 受限使用；上游预训练语料不公开且无法独立复核，不随项目分发 | HF revision、PyTorch 权重与 9 个配置/许可成员 SHA-256 已冻结，见 `models/member-b-claim-training-model.candidate.lock.json` | 资产身份 PASS、许可 APPROVED_RESTRICTED；锁工具整改待复验，真实 backend、两样本冒烟与 execution activation 前不得开训或打包权重 |
| BGE-M3 | 检索与评论向量 | candidate | MIT（模型卡快照与 revision 已锁定） | 模型卡为 MIT；训练数据限制仍需决赛前复核 | revision 与主权重 SHA-256 已锁定，见 `models/member-b-models.lock.json` | RTX 4060 中文向量冒烟通过；训练数据复核前不改为 approved |
| bge-reranker-v2-m3 | 检索重排 | candidate | Apache-2.0（模型卡快照与 revision 已锁定） | 模型卡为 Apache-2.0；训练数据限制仍需决赛前复核 | revision 与主权重 SHA-256 已锁定，见 `models/member-b-models.lock.json` | RTX 4060 中文重排冒烟通过；训练数据复核前不改为 approved |
| SigLIP 2 | 图文一致性粗筛 | candidate | Apache-2.0（模型卡快照已锁定） | 模型卡为 Apache-2.0；训练数据限制仍需决赛前复核 | revision 与 7 个文件 SHA-256 已冻结，见 `models/member-a-xmodal-models.lock.json` | 本机真实跨模态运行通过；不作真假裁决，训练数据复核前不改为 approved |
| InsightFace 预训练模型 | 人脸识别/对齐研究对照 | blocked_for_delivery | 代码 MIT | 官方预训练模型仅限非商业研究，另行授权前不可交付 | 未冻结 | 不进入 MVP，不做身份识别 |
| TruFor | 研究对照 | blocked_for_delivery | 非宽松再分发许可 | 待核验 | 未冻结 | 不进入必要依赖 |
| RITA | 研究上界 | blocked_for_delivery | 当前仓库未见 LICENSE | 待核验 | 未冻结 | 不进入必要依赖 |

## 每个候选批准前必须补齐

```text
model_name:
intended_task:
model_revision_or_commit:
source_repository:
weight_download_url:
code_license_and_snapshot:
weight_license_and_snapshot:
base_model_license:
training_data_notice:
commercial_or_competition_use_allowed:
redistribution_allowed:
downloaded_file_sha256:
local_modifications:
target_hardware_result:
known_limitations:
reviewer_and_date:
```

规则：许可不明确时保持 `candidate` 或 `blocked_for_delivery`；不得把模型权重直接提交到仓库，除非许可与比赛规则均明确允许。

运行档位：`local_fixture` 不调用正式模型；`local_fallback` 在两台 8GB 显存电脑上完成离线保底；`server_standard` 在预计 RTX 5090 32GB Linux 服务器上完成正式模型推理、训练和评测。服务器型号、显存、驱动、CUDA、账号、共享盘与磁盘配额在首日实测前均视为未确认。
