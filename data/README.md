# 数据目录说明

## 私有人脸受控落库候选（不等于正式准入）

A 已批准的 40 Case/96 图合同可生成独立私有版本；原图、源 JSON 和治理 sidecar 不进入 Git/LFS。复制/verify 工具已由 A `639c1c5c94d58b3e527a848327659c2aaa244dd4` PASS，但候选输出仍 `consumer_authorized=false`，不启动训练、不放行正式指标。

```powershell
python -m scripts.prepare_private_face_release '<已验证 prepared v3>' --output '<仓库外新的私有候选目录>' --version face_restricted_release_candidate_2026-09-14_v1
python -m scripts.prepare_private_face_release '<候选目录>' --version face_restricted_release_candidate_2026-09-14_v1 --verify-only
```

输出包含 `dataset/` 的 179 个冻结文件和外层 `candidate_receipt.json`。校验回执必须完整重建、逐字节比较，不能只重算包内哈希；验证成功仍为待工具复核候选。失败目录保留调查，不按回执是否存在判断成功，也不复用/覆盖。后续消费需重新校验或使用当次 owned bytes，不直接使用历史成功后的可变路径。

## 受限用途准入申请与消费门禁

```powershell
python -m scripts.private_face_consumption_gate '<候选目录>' --version face_restricted_release_candidate_2026-09-14_v1 --request-output '<仓库外私有申请JSON>'
```

申请用途仅 `internal_unlabeled_preparation`（内部无标签数据准备，不是启动训练），继承40Case逐项治理、人物组/train与179冻结成员SHA。A a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f批准申请/门禁，3c122a35ee07c65970fc5eb50ddf956b9576e360批准proposal，1af6ce19cb96a7dd76153cd672ba6a2218b89f00确认生产字节PASS。生产1812bytes/SHA e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5/冻结常量不变，现仅可通过门禁受限消费。本端已完成一次40Case/96图内存读取/哈希/解码准备，未导出图片、未使用监督真假标签。训练、正式指标、公开分发和新增正式Manifest未获批准；不能通过修改包内回执、CLI开关或替换批准配置放行。

```powershell
python -m scripts.prepare_private_face_activation '<已批准申请JSON>' --output '<仓库外新的私有activation提案目录>'
```

此命令为已审历史proposal准备工具，仅在生产PENDING时产生拟registry和activation回执，不写生产、不改指纹、不consume；当前生产已落盘，运行该准备命令将拒绝。旧私有proposal和回执保持原样。生产字节确认已通过，首次受限准备见 docs/implementation_records/private-face-first-internal-preparation-2026-09-14.md；此批准不授权训练或指标。输出已有目录拒绝覆盖。

```text
data/
├─ cases/             # 版本化完整 Case、图片和弱标注；图片由 Git LFS 管理
├─ source_material/   # 原始/合成联调素材，不自动等于完整案例或评测集
├─ raw/               # 本地只读原始数据（默认不提交）
├─ interim/           # 本地中间数据（默认不提交）
├─ splits/            # train/validation/test 分组清单
├─ annotation_review_queue.jsonl
└─ dataset_manifest.jsonl
```

当前仓库包含两层数据：

- `source_material/synthetic_image_pairs_v1/`：15 组、30 张全合成成对图片，无精确像素掩码，也没有完整正文和评论；
- `cases/case_smoke_001`—`case_smoke_012`：从其中 12 组生成的 `smoke_v1` 合同联调 Case，包含正文、before/after 图片、两条全合成评论、Manifest 宣称跨度和弱多边形区域标注。

12 例弱标注不是逐像素金标准，当前状态为等待成员 A 独立复核；只能用于定性定位和 Adapter 冒烟，不能用于 Pixel-IoU、Pixel-F1 或训练监督。正式量化案例仍必须符合[数据与运行合同](../docs/数据与运行合同.md)和[数据卡](../DATA_CARD.md)。

当前素材校验命令：

```powershell
python scripts/validate_dataset.py data/source_material/synthetic_image_pairs_v1 `
  --output artifacts/source_pairs_validation.json
```

校验通过但出现“全合成基准图、无像素掩码”警告是预期行为，表示文件结构完整，不表示素材具备正式评测资格。

重新生成 12 例（目标已存在时会拒绝覆盖）：

```powershell
python scripts/build_smoke_cases.py
python scripts/build_annotation_review_sheet.py
```

完整 Case 校验：

```powershell
python scripts/validate_dataset.py data `
  --manifest data/dataset_manifest.jsonl `
  --output artifacts/smoke_cases_validation.json
```

校验器会检查 Case Schema、Case ID、图片解码、原图 SHA-256、Manifest 原始资产哈希、文字跨度、评论引用、掩码解码及掩码与 after 图片尺寸。

生成赛事建议格式提交包：

```powershell
python scripts/build_submission_package.py data `
  --manifest data/dataset_manifest.jsonl `
  --output-dir artifacts/submission_v1 `
  --zip-path artifacts/trustlens_test_dataset_v1.zip
```

脚本要求每条 DatasetManifest 有 `case_path`，并从 Case 中读取正文、图片和评论。
默认只接受 `team_owned` 或 `team_authorized` 许可；团队完成独立许可复核后，可用
可重复的 `--approved-license <精确值>` 显式增加本次构建允许值。`pending` 类许可、
本地/私有来源路径及正文或评论中的明显邮箱、手机号、身份证号都会失败关闭。
源图和复制后的图片都必须实际解码且不超过 4000 万像素，并拒绝扩展名与真实格式
不符、动画图、非 JPEG/PNG/WebP 格式及含作者、GPS、相机序列号等敏感 EXIF 的
文件。构建器与独立 ZIP 审计共用同一检查实现。目录和 ZIP 均先在临时区构建并
校验，只有两轮 ZIP 完整性验证通过后才发布；失败不留下候选输出。目标已存在时
仍拒绝覆盖。

当前 12 例 smoke 的许可值包含 `pending_final_terms_review`，因此在最终条款复核并
更新 Manifest 前，正式提交包构建被预期阻断；这不影响其内部合同联调用途。

正式候选 ZIP 生成后必须再由独立审计器复核。该命令不把 ZIP 解压到磁盘，会重新
检查重复/加密/危险路径、条目数、文件与总大小、压缩比、允许的目录拓扑、内嵌
Manifest 的逐文件大小和 SHA-256、图片实际解码、像素/格式/动画/EXIF 门禁，以及
明显隐私信息：

```powershell
python scripts/audit_submission_package.py artifacts/trustlens_test_dataset_v1.zip `
  --expected-sample-count 300 `
  --output artifacts/trustlens_test_dataset_v1.audit.json
```

审计器还会把每个 `README.txt` 的许可、样本 ID、评论声明与图片映射同 ZIP 实际
内容交叉核对；新增许可值和构建器一样必须用 `--approved-license <精确值>` 明确
传入。只有顶层 `status=passed` 且 `failed_checks=[]` 的候选包才能进入人工终审。

正式建设目标仍固定为 300 个独立主案例和 700 个同组鲁棒性变体，不能把这 12 例扩大解释成正式性能集。数量、分布、split 和截止日期见 `DATA_CARD.md` 与 `docs/项目执行看板.md`。`data/cases/` 中图片由 Git LFS 管理；第三方模型权重不进入 Git/LFS。

在 B-DATA-300 尚未冻结时，可先从 15 组全合成 pair 构建 300 张预览级图像变体，用于验证生成、哈希和后续鲁棒性流水线。每张源图固定派生 JPEG 压缩、缩放往返、中心裁剪、亮度 gamma、水印和模拟截图共 10 种变换；输出位于 Git 忽略的 `artifacts/`，全部保持 `formal_admission=false`、`split=unassigned_preview`，不得计作独立 Case 或正式 700 变体：

```powershell
python scripts/build_image_variant_preview.py `
  --source-root data/source_material/synthetic_image_pairs_v1 `
  --output-root artifacts/image_variant_preview_300

python scripts/validate_image_variant_preview.py `
  --root artifacts/image_variant_preview_300
```

在冻结 AIDE 环境中可一次加载模型后跑完整 300 图矩阵。输出是未校准原生分数漂移诊断，不是鲁棒准确率：

```powershell
& '<AIDE Python 路径>' scripts/run_aide_variant_matrix.py `
  --preview-root artifacts/image_variant_preview_300 `
  --source-root-images data/source_material/synthetic_image_pairs_v1 `
  --source-root '<AIDE 源码目录>' `
  --checkpoint '<AIDE checkpoint>' `
  --output artifacts/aide_variant_matrix_300.json
```

CO-SPY 可对同一冻结 Manifest 运行互补矩阵；必须使用本地 CLIP 快照与三份锁定权重：

```powershell
& '<CO-SPY Python 路径>' scripts/run_co_spy_variant_matrix.py `
  --preview-root artifacts/image_variant_preview_300 `
  --source-root-images data/source_material/synthetic_image_pairs_v1 `
  --source-root '<CO-SPY 源码目录>' `
  --semantic-weights '<semantic_weights.pth>' `
  --artifact-weights '<artifact_weights.pth>' `
  --fusion-weights '<fusion_weights.pth>' `
  --clip-model '<本地 CLIP 模型目录>' `
  --output artifacts/co_spy_variant_matrix_300.json
```

评论变体也可在正式 300 Case 冻结前构建 200 条预览记录，验证字段缺失、时间拉长、评论稀释和重复模板的合同链；每条记录保留父 Case、group 与 split，但标签继承仍未批准：

```powershell
python scripts/build_review_variant_preview.py `
  --data-root data `
  --dataset-manifest data/dataset_manifest.jsonl `
  --target-count 200 `
  --output-root artifacts/review_variant_preview_200

python scripts/validate_review_variant_preview.py `
  --root artifacts/review_variant_preview_200
```
