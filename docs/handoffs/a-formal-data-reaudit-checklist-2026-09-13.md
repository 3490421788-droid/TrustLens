# A 正式数据整改复验清单（2026-09-13）

## 冻结输入

- B 基线：以本记录所在 `integration/INT-M2-UNIFIED` 的远端完整 SHA 为准。
- A 前次裁决：`a/A-FORMAL-DATA-ADMISSION-2026-09-13@f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0`。
- 私有交接总目录：A正式数据复验_2026-09-13_v1（私有分享链接已移除）。
- 每个子目录都含 `parts_manifest.json` 和 `reassemble_review_package.ps1`。先按清单核对每片 SHA-256，再重组并核对整包 SHA-256；评论包未分片。
- 本轮只申请独立复验，不预填 A 的 `reviewed_by_role`、批准时间、正式标签或冻结 split；正式 Manifest 新增仍为 0。

## 私有包与整包哈希

| 域 | Drive 子目录 | 分片/ZIP | 整包字节 | 整包 SHA-256 |
|---|---|---:|---:|---|
| 历史产品 | a_reaudit_old_product_2026-09-13_v1（私有分享链接已移除） | 23 | 766145325 | `f61f0250317f3202c70f902960b28ac9cf979191d4cacc07deb45eba58532bcc` |
| 22 合成 Case | a_reaudit_synthetic_2026-09-13_v1（私有分享链接已移除） | 2 | 50800130 | `b4a96e5ec015b74359d2fe37e7d2a03450eb3b18a9ed104a503aa11669567477` |
| Image 2.5 | a_reaudit_image25_2026-09-13_v1（私有分享链接已移除） | 2 | 34434101 | `db85082c69659d3a872fdefeb8dd581e4d971fe35ab48ff084de8b2ac72b1382` |
| 人脸增量 | a_reaudit_face_delta_2026-09-13_v2（私有分享链接已移除） | 3 | 100440480 | `ecb8de1ec04dd8da900ef27661e61463f4c65294c165277b91f105f109c29967` |
| 评论 | a_reaudit_comments_2026-09-13_v1（私有分享链接已移除） | 1 | 235225 | `14ec0a5ac1bd5687633ad3afe21b7ff64bd9f3c91005f81ae21bb700da8b5803` |

上传后已逐子目录回读：文件数依次为 25、4、4、5、3（含清单和重组脚本），名称与大小均和本地一致。未修改 Drive 共享权限。

## A 逐域复验要求

### 历史产品 24 Case

1. 复算 66 张原件至干净 RGB PNG 的输入/输出哈希、显示方向和无 EXIF/XMP/text 条件；核对 Case、DRAFT Manifest、DRAFT GroundTruth 与回执闭合。
2. 将 `domain_governance_DRAFT.json` 中逐组四类用途声明作为待核验证据，不把用户声明写成独立权利凭据。
3. `source_028`/`source_041` 用户声明为非同实物；在 A 独立确认前仍保留旧保守同 split 约束。核对 `source_032` 的“作为护肤品”类别说明。
4. 标签只可保持 `indeterminate/weak`，除非 A 获得额外独立真值；由 A 决定是否准入、用途限制和 split。

### 人脸 40 Case

1. 以旧五包为冻结基包，用 `face_admission_delta_v2` 复验 8 个 Case 覆盖、16 张新去元数据 PNG、原件备份 SHA、人工版 SHA 和新 Case SHA。
2. 核对 38 来源组/120 图的用户人物关系声明与 40 Case 的 `person_group`；同一 `person_group` 不得跨 split。
3. 复算 `source_001`/`source_015` 的 HEIF 解码链；检查 013、017、021、009、020、022、025、026 的原尺寸隐私结论。
4. 人工处理参数未知，26/32 字节改变、6/32 未变；7 张残留视觉发现仍披露，用户“这些不影响”不是 A 隐私放行。
5. 四类用途和被摄者同意均为用户声明、未独立核验；before/after 和无历史修图声明不能替代正常/篡改真值。

### 22 合成 Case 与 8 个 Image 2.5 Case

1. 合成 v3 应核对安全相对 Case 路径、去“全合成”提示的生产正文、原生成组约束及两个正式验证入口；带提示历史正文永久不得进盲测。
2. Image 2.5 v2 应核对 8 Case/16 图/8 mask、父子哈希与同组约束；`exact_model_id=null` 必须保持，不得倒填。
3. 用户声明无未登记第三方素材且同意四类用途，但仍由 A 独立判断许可是否充分。
4. 评论与 mask 默认只作 Evidence；若无独立真值，保持 `indeterminate/weak`，不进入正式效果指标。

### 评论 9 产品组 / 835 候选

1. 核对原始 850 的不可逆行哈希分割：835 候选 + 15 排除，交集为空、覆盖完整；复核 9 个产品级 URL 和缺失字段策略。
2. 平台许可当前仅有用户“已取得”声明、没有附件；由 A 决定能否验证。不得把声明直接写成平台书面许可。
3. 账号行为证据为“无”，因此全部评论必须保持 `indeterminate/weak`，不得据文本相似或模型分数判 organic/coordinated。
4. 复跑 `scripts/validate_comment_adjudication_return.py`；京东三组与天猫六组仍按两个连通约束簇处理，同一 reviewer 不得跨 split。
5. 若 A 认为许可证据仍不足，应保留 `BLOCKED` 或 `retain_unlabeled`，并精确列出缺件；不能为了通过制造确定性标签。

## 回传格式

A 请在新分支逐 Case/逐产品组回传：决定、依据、用途限制、标签/强度、`person_group`/constraint group、split、是否冻结、审核角色与含时区时间。报告需另列仍未通过项和可执行退出条件，并给出专项测试、全仓测试、Git LFS、数据/GT 验证结果。

本轮不创建 PR、不合并 `main`。A 的 `PASS` 或 `PASS_WITH_NOTES` 仍不自动修改正式 Manifest；后续落库须单独提交并复验。
