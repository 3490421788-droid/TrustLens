# A 正式数据整改复验验证日志（2026-09-13）

基线：`integration/INT-M2-UNIFIED@d1ecbd7f15fd95cae6a20dad2764262563efc978`

## 私有交接包

| 包 | 成员数 | SHA-256 | 结果 |
|---|---:|---|---|
| `a_reaudit_comments_2026-09-13_v1.zip` | 27 | `14ec0a5ac1bd5687633ad3afe21b7ff64bd9f3c91005f81ae21bb700da8b5803` | PASS |
| `a_reaudit_face_delta_2026-09-13_v2.zip` | 46 | `ecb8de1ec04dd8da900ef27661e61463f4c65294c165277b91f105f109c29967` | PASS |
| `a_reaudit_image25_2026-09-13_v1.zip` | 51 | `db85082c69659d3a872fdefeb8dd581e4d971fe35ab48ff084de8b2ac72b1382` | PASS |
| `a_reaudit_old_product_2026-09-13_v1.zip` | 123 | `f61f0250317f3202c70f902960b28ac9cf979191d4cacc07deb45eba58532bcc` | PASS |
| `a_reaudit_synthetic_2026-09-13_v1.zip` | 140 | `b4a96e5ec015b74359d2fe37e7d2a03450eb3b18a9ed104a503aa11669567477` | PASS |

五包均完成安全相对路径、无重复成员、无符号链接、逐成员 CRC 读取。16 份回执中 11 份含普通 `files` 映射，共复算 744 个载荷的大小与 SHA-256，0 错误；其余 5 份为专用摘要回执，由外层回执覆盖。

## 逐域机器校验

- 历史产品：24 Case、66 图、23 组；`validate_dataset.py` 0 errors/0 warnings；DRAFT GT 24 条通过，正式指标输入为 0。
- 66 条原 JPEG -> RGB PNG 派生链：66/66 输入哈希在旧四包中唯一命中，66/66 输出字节、显示像素、Case 引用一致；PNG 未检出 EXIF/XMP/text。48 张输入 Orientation=6、3 张=1、15 张缺失；缺失项按默认 1 处理后显示方向一致。
- 合成：22 Case、29 图、7 mask；数据与 DRAFT GT 均通过，生产正文 0 条“全合成”提示泄漏，正式指标输入为 0。
- Image 2.5：8 Case、16 图、8 mask；数据与 DRAFT GT 均通过，`exact_model_id=null` 保持，正式指标输入为 0。
- 评论：835 候选 + 15 排除，ID 交集 0、并集 850；9 产品组覆盖完整，12 条缺时间、96 条缺购买状态与声明策略一致。A 私有返回全部设为 `retain_unlabeled`/`indeterminate`，专用 `comment_return_governance_v1` 下校验通过：9 簇、835 条、0 determinate、`formal_calibration_unlocked=false`。
- 评论包提供的统一 `formal_data_reaudit_governance_v1` 不能直接作为评论校验器要求的专用治理对象；A 已在私有返回区生成专用对象，未将评论正文或全量 Comment ID 写入 Git。

## 人脸增量

- 40 Case 治理记录、38 source group 和 person group 覆盖已读取；全部未通过项 split 保持 null，受限通过项统一建议 train，不发生同 person group 跨 split。
- 8 个 Case 覆盖、16 张发布图：Case/图片/变换文件/外层回执哈希闭合；32 条人工来源记录为 26 changed、6 unchanged，16 张入选图均可通过 `manual_privacy_edit_sha256` 追到人工版。
- `source_001`/`source_015`：4 个解码输出字节与显示像素哈希闭合，并与旧 Case PNG 逐像素一致；输入 SHA 与旧 `original_inventory.json` 一致。HEIF 原件未随包提供，因此 A 未重新读取原件字节。
- 原尺寸视觉复核仍不通过 5 Case：009、013、017、020、026。详情与退出条件见主报告及 `not-passed.csv`。
- 16 张覆盖图中的 5 张保留 ICC 色彩配置，含设备厂商描述但无序列号/GPS/拍摄时间；列为非阻塞数据最小化备注。

## 仓库门禁

- 正式数据专项：`74 passed`。
- Python 全仓：`796 passed, 1 xfailed`。
- `git lfs fsck`：OK。
- 仓库 `data/dataset_manifest.jsonl`：12 Case、24 图、12 mask，0 errors、0 warnings。
- 三个私有 DRAFT GT：24 + 22 + 8 条全部通过，批准标签数均为 0。
- `git diff --check`：PASS。

私有 ZIP、图片、评论正文、全量评论映射、人物原始路径和本地联系表仅保存在 Git 忽略的审阅区，未进入 Git/Git LFS。
