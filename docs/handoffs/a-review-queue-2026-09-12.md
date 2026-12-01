# A 待审核队列（2026-09-12）

## 私有 ZIP 上传回执

- 文件名：`a_review_queue_2026-09-12.zip`
- Google Drive“比赛数据”链接：
  `（私有分享链接已移除）
- 文件 ID：`1rwkYsg4AhgukYNZiGluvU1Fw1xlwfCYm`
- 本地与上传前 SHA-256：
  `7b28638f0df5afd48eb0dc8fd99674940c4dde9040bd361f7b1705346b78b190`
- 本地大小：`199727` bytes
- Drive 回读大小：`199727` bytes
- 上传与目录回读状态：`passed`
- Drive 回读创建时间：`2026-09-12T12:01:20.071Z`

上传前已检查目标目录不存在同名文件；上传后以 Drive 文件列表回读文件名、文件 ID、
MIME `application/zip`、大小和可下载状态。未修改目录或文件既有共享权限。

## 可立即审核

| 优先级 | 审核项 | 冻结范围 | A 需要给出的结论 | 仍保留的边界 |
|---|---|---|---|---|
| P0 | `INT-M2` 通用真实 Run 交接构建器复验 | `integration/INT-M2-UNIFIED@dd255fe4ea7dc9545e690ab467dad056cd10a3a3` | 对模型文件误装、冻结复制竞态及独立 ZIP 审计给出 `PASS/PASS_WITH_NOTES/CHANGES_REQUESTED` | 双方延期的 P2 Markdown 门禁不在本轮 |
| P0 | `B-STRESS-01` 本机压力证据 | 本 ZIP 内 `b_stress_01_review_handoff_2026-09-12.zip`，SHA-256 `23c993dc45d8dc1e076ee01de58c73326289491a91e8f3e6a824a1168b46fef3` | 复算 20 次可比 Run、三组稳定性、失败率、fallback 率、P50/P95 与效果指标边界 | 不要求服务器复跑；不得把工程稳定性写成准确率 |
| P1 | `B-VISION-01` IML-ViT Adapter 合同审计 | `b/B-VISION-01@1010f2615e46765933e40983f1e204482ea89216` | 审核输入哈希、预处理、Evidence/Artifact 事务、掩码定位与失败恢复 | A 若无 IML-ViT 资产，可先完成代码/合同审计；真实模型复跑单列为外部阻塞 |
| P1 | `B-REVIEW-01` 评论取证本地合同审计 | `b/B-REVIEW-01@37c679c528922d4b336d1f41ff8cc07f6a6f6b5b` | 审核 Comment ID 追溯、UTC+8 时间窗、风险分边界、JSON/SVG 事务和 1000 评论稳定性 | 正式评论开发集、阈值校准、正常促销误报率和服务器档仍未完成，不能直接判 `DONE` |
| P1 | `INT-DEMO-01` 四分钟离线/预跑 UI 彩排 | `integration/INT-M2-UNIFIED@dd255fe4ea7dc9545e690ab467dad056cd10a3a3` | 按脚本记录实际用时、关键页面证据和 `PASS/PASS_WITH_NOTES/CHANGES_REQUESTED` | fixture、预跑真实快照和现场真实推理必须明确区分；无需服务器 |

## 已关闭，不重复审核

- 第二批 88 个候选 Case：A 已 `PASS_WITH_NOTES`，`reviewed_at` 修正及回传校验已闭合；
- Image 2.5 四项 P1：A 已在
  `a/A-REVIEW-B-DATA-IMAGE25-01@ef6675297a7f462e4c8172aa0e5660e6115dd43b`
  给出 `PASS`；
- `B-AIGC-01`：A 已在
  `a/A-REVIEW-B-AIGC-01@abbbea0daa5e49a69ff563b7e8af3abe4af4975d` 给出
  `PASS`；
- `A-UPLOAD-01`：B 已在
  `b/B-REVIEW-A-UPLOAD-01@3c214185796a63892c6c4e89600b8989eff23911` 给出
  `PASS`。

## 尚未具备 A 正式审核条件

- `B-DATA-60/120/180/240/300`：正式 Manifest 仍未达到对应数量，候选数据不能代替正式准入；
- `B-ROBUST-01`：当前只有无批准真值的变体诊断，正式未知源、消融和盲测仍依赖
  `B-DATA-300`；
- `B-TRAIN-60/300`、`B-BASELINE-01`：依赖正式数据冻结；
- `B-SERVER-01` 及服务器 standard 指标：本轮明确排除；
- P2 Markdown 门禁：继续按双方决定延期。

## ZIP 内容与复核入口

本外层 ZIP 只包含本清单、相关 Git 审核说明，以及已经过独立校验的 B-STRESS 私有
证据 ZIP；不含模型权重、原始图片、原始评论或正式数据。B-STRESS 内层包可运行：

```powershell
python scripts/audit_stress_review_handoff.py `
  b_stress_01_review_handoff_2026-09-12.zip
```

预期返回 `status=passed`、`evidence_file_count=27`、`zip_member_count=29` 及固定 SHA。
A 的每项回复请包含审核项、完整被审 SHA、结论、P1/P2 列表和实际复跑命令；不要创建
PR，不要合并 `main`，不要修改正式数据标签。
