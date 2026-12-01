# A 人脸五 Case 隐私整改终验（2026-09-14）

## 冻结输入

- A 前次复验：`a/A-FORMAL-DATA-REAUDIT-2026-09-13@ec3d38ad3d8fc254ec8b99fd94ee622783c48135`。
- 前次人脸基包：`a_reaudit_face_delta_2026-09-13_v2`，整包 SHA-256 `ecb8de1ec04dd8da900ef27661e61463f4c65294c165277b91f105f109c29967`。
- 本次只覆盖 A 未通过的 `real_009`、`real_013`、`real_017`、`real_020`、`real_026`，不重审此前 35 个已受限通过 Case。

## 私有交接包

- 文件：`a_reaudit_face_closure_2026-09-14_v4.zip`
- 本地路径：`/path/to/workspace/private_intake/a_reaudit_face_closure_2026-09-14_v4/a_reaudit_face_closure_2026-09-14_v4.zip`
- 大小：30,046,167 bytes
- SHA-256：`b8eb950edf199cf2856706d6276b96715451227ce1ae08693e5ca37788e84fd6`
- Google Drive“比赛数据”：（私有分享链接已移除）
- Drive 文件 ID：`10E5J_VnvipqmLn44HC59NR-7Wn65wZM4`

上传前同名查询为空；第二次上传返回 `success=true`。上传后按文件 ID 回读名称、`application/zip`、30,046,167 bytes 和父目录 `[redacted]` 均一致。未修改共享权限；不将元数据回读表述为远端字节 SHA 复算。

## 本端验证

- 5 个 Case、10 张完整发布图片、21 个 delta 受管文件闭合。
- 图片全部为 RGB PNG，无 EXIF、XMP、ICC 和文本块。
- 每图记录原始 SHA、上次发布 SHA、用户覆盖版 SHA 和本次干净发布 SHA。
- Case 图片引用、派生链、索引及回执 SHA 全部复算通过。
- ZIP 22 个载荷成员，CRC 通过；正式 Manifest 新增仍为 0。

复验命令：

```powershell
python scripts/validate_face_reaudit_closure_delta.py <解包后的payload/face_reaudit_closure_delta>
```

## 请 A 终验

1. 对 10 张发布 PNG 做原尺寸视觉复验，重点确认先前五项隐私问题已关闭：009 旧基包隐私、013/017 背景第三人或文字、020 机构制服文字与资料区、026 第三人。
2. 复算原始版、上次发布版、用户覆盖版和干净发布版四段 SHA 链，核对 Case、索引及回执。
3. 若通过，请逐 Case 回传决定、依据、用途限制、`indeterminate/weak`、`person_group`、split、审核角色和含时区时间。
4. 不因本端视觉检查自动批准；A 的通过也不自动写入正式 Manifest，正式落库另行提交和验证。

本轮不创建 PR、不合并 `main`。
