# TrustLens 文档索引

## 快速上手与展示

- [本地演示与分层快速上手](../README.md#快速上手)
- [项目架构与演示](showcase/README.md)
- [环境与依赖要求](环境与依赖要求.md)
- [9B 候选部署配置](../configs/deployment/README.md)
- [四分钟现场演示脚本](demo/int-m2-live-demo-runbook-2026-09-11.md)

## 架构与技术路线

- [产品范围](product_scope.md)
- [美妆内容联合取证 Agent 技术路线](美妆内容联合取证Agent技术路线.md)
- [数据与运行合同](数据与运行合同.md)
- [服务器实验合同](服务器实验合同.md)

### 模块接入与评测记录

- [评论取证链](implementation_records/int-m2-review-chain-2026-09-10.md)
- [AIGC 检测链](implementation_records/int-m2-aigc-chain-2026-09-10.md)
- [宣称核验 RAG 链](implementation_records/int-m2-rag-chain-2026-09-11.md)
- [IML-ViT 定位链](implementation_records/int-m2-iml-vit-chain-2026-09-11.md)
- [跨模态链](implementation_records/int-m2-xmodal-chain-2026-09-11.md)
- [Evidence 前端展示](implementation_records/int-m2-evidence-ui-2026-09-11.md)
- [方法页运行档与评测边界](implementation_records/int-m2-method-readiness-ui-2026-09-11.md)

- [评测就绪度记录](implementation_records/int-m2-evaluation-readiness-2026-09-11.md)
- [OCR 模型锁记录](implementation_records/int-m2-ocr-model-lock-2026-09-11.md)
- [可复现实链演示记录](implementation_records/int-m2-reproducible-demo-2026-09-11.md)
- [八模块 HTTP 冒烟记录](implementation_records/int-m2-eight-module-http-smoke-2026-09-11.md)
- [本地压力基线](implementation_records/int-m2-local-stress-summary-2026-09-11.md)
- [八模块真实 HTTP 20 次稳定性](implementation_records/int-m2-full-http-stability-2026-09-11.md)
- [跨模态长尾分段剖析](implementation_records/int-m2-xmodal-latency-profile-2026-09-11.md)
- [300 图像变体预览流水线](implementation_records/int-m2-image-variant-preview-2026-09-11.md)
- [200 评论变体预览流水线](implementation_records/int-m2-review-variant-preview-2026-09-11.md)
- [AIDE 300 图鲁棒性预览](implementation_records/int-m2-aide-robustness-preview-2026-09-11.md)
- [CO-SPY 300 图鲁棒性预览](implementation_records/int-m2-cospy-robustness-preview-2026-09-11.md)
- [AIGC 转码与聊天截图 390 图预览](implementation_records/int-m2-aigc-transcode-preview-2026-09-11.md)
- [AIGC 双路共同漂移与 JPEG 质量门禁](implementation_records/int-m2-aigc-shared-drift-gate-2026-09-11.md)

## 数据与模型合规

- [模型清单与合规门禁](../MODEL_MANIFEST.md)
- [数据卡与合成样例边界](../DATA_CARD.md)
- [机器生成的素材审核总账摘要](status/material-review-ledger-summary.md)
- [评论对照数据采集方案与填写模板](handoffs/comment-control-acquisition-plan-2026-09-13.md)
- [安全与隐私政策](../SECURITY.md)

固定演示用于工程联调。12 组合成 smoke Case 缺少真实域对照，弱区域掩码无法作为像素金标准。未校准风险分数只作核查线索。

## 开发与历史归档

- [贡献指南](../CONTRIBUTING.md)
- [公开发布前人工清单](open-source-release-checklist.md)
- [赛事要求与验收清单](../competition_requirements/赛事要求与验收清单.md)
- [原 README 与赛事进度记录](archive/competition-progress-log-20261018.md)
- [项目执行看板](项目执行看板.md)
- [2026-10-11 终审报告](reviews/final-local-review-20261011/README.md)
- [归档映射和恢复说明](archive/main-unification-20261011/README.md)
- [A 独立复核 INT-M2 就绪度](handoffs/a-review-int-m2-readiness-2026-09-11.md)
- [2026-09-11 工作远程同步记录](implementation_records/int-m2-remote-sync-2026-09-12.md)
- [仓库发布审计记录](implementation_records/int-m2-repository-release-audit-2026-09-12.md)
- [INT-M2 A 审查整改与真实 Run 交接](implementation_records/int-m2-a-review-remediation-2026-09-12.md)
- [提交包发布门禁记录](implementation_records/int-m2-submission-release-gate-2026-09-12.md)
- [提交 ZIP 独立审计记录](implementation_records/int-m2-submission-archive-audit-2026-09-12.md)

### 历史数据审核

以下为原阶段材料。“待审”和“暂停”描述当时状态。

[A 正式数据整改复验清单](handoffs/a-formal-data-reaudit-checklist-2026-09-13.md)：五个新版私有包、整包哈希、Drive 目录与逐域退出条件；当前已准备好交 A，仍未正式准入。

[正式数据整改交接完成记录](implementation_records/formal-data-reaudit-handoff-2026-09-13.md)：人脸增量覆盖、四域治理、分片上传与回读边界。

[用户待补事实清单](handoffs/user-remediation-inputs-2026-09-13.md)与[第二轮本地整改](implementation_records/formal-data-remediation-local-round2-2026-09-13.md)：全部完成后再交A。

[用户四类用途与人脸同意声明](implementation_records/user-data-permission-declaration-2026-09-13.md)：已确认，独立许可复审待完成，不自动撤销原限制。

[四域正式数据整改进展与待补证据](implementation_records/formal-data-remediation-2026-09-13.md)：v3工程整改包上传成功；其余授权/隐私/标签阻塞不自动放行。

[A正式数据审核结果接收与受限准入边界](implementation_records/a-formal-admission-received-2026-09-13.md)：已收到四域裁决，不等于Manifest已新增。

[本地工作树盘点与整理保护清单（2026-09-13）](implementation_records/local-repository-organization-2026-09-13.md)：当前入口、未提交内容和保留边界；开发继续暂停等待A。
