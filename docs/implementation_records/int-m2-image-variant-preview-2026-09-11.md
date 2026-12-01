# INT-M2 300 图像变体预览流水线

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 任务：为 `B-VAR-IMG` 提前闭合可复现生成和校验链，不等待尚未冻结的 B-DATA-300。
- 结果：15 组、30 张全合成源图各派生 10 种确定性变换，共 300 张；独立复验 300/300 解码与哈希通过。
- 状态：`B-VAR-IMG=DOING`；正式准入数为 0，不计作主案例或正式鲁棒性集。

## 变体配方

每张源图生成以下 10 种变体，每种全数据集 30 张：

1. JPEG quality 95、80、60；
2. 0.75、0.50 倍下采样后恢复原尺寸；
3. 中心保留 95%、85% 后恢复原尺寸；
4. gamma 0.85；
5. `SYNTHETIC PREVIEW` 水印覆盖；
6. 90% 内容缩放、灰色画布与 JPEG 85 的模拟截图。

“模拟截图”是确定性图像退化配方，不是假称来自真实浏览器或手机截图。所有变换保持输出宽高与源图一致，便于后续模型输入矩阵对比；本批源素材没有像素金标准，因此 Manifest 固定 `pixel_mask_available=false`。

## Manifest 与准入边界

每条记录包含：

- 唯一 `variant_id`、父 pair、父角色与父 `group_id`；
- 源/输出相对路径、SHA-256、字节数和解码尺寸；
- 操作名和完整参数；
- `split=unassigned_preview`；
- `formal_admission=false`、`label_inheritance=not_approved`。

正式 B-DATA-300 冻结后，只有来源、许可、父 Case、split 和标签继承均复核通过的条目才能进入正式 700 变体 Manifest。同源变体必须留在父 Case 所属 split，不能把 300 张派生图冒充 300 个独立案例。

## 真实产物复验

- 目录：`artifacts/image_variant_preview_300_2026-09-11_v2/`（Git 忽略）
- 文件：300 张图片 + Manifest + Summary，共 302 个文件、371142003 字节。
- 独立校验：`status=passed`、`record_count=300`、`decoded_image_count=300`、`error_count=0`。
- 源 Manifest SHA-256：`1229d1cd95108874042832910eb2db1dabccbd8f7abaa5c430aefcc16a9e91ba`
- 变体 Manifest SHA-256：`10528b4f111016556c7a8c99f713586f222bc44273bf1b76780f127f97a554c7`
- Summary SHA-256：`a76fbf2d2334b65c17ffa41fd3e302c25abce3d2faff62e0b7ba08a74e19c57e`

校验器不信任 Summary，会逐条拒绝重复/空 ID、重复或越界路径、缺文件、SHA/字节数/尺寸不一致、解码失败、非 false 的正式准入标记以及汇总计数漂移。生成器拒绝覆盖已有目录，并在发布前对临时目录执行同一校验。

## 已知限制

- 30 张源图全部由同一类生成工具产生，不能代表真实平台域。
- 当前配方不产生新的语义内容，也不增加主案例数量。
- 当前无像素精确掩码，不能据此计算 Pixel-IoU/Pixel-F1。
- 正式鲁棒性指标必须在批准的 GroundTruth 和冻结模型上另行计算。
