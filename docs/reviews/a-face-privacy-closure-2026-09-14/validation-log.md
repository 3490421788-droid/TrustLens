# A 人脸五 Case 隐私整改终验验证日志（2026-09-14）

审核角色：`member_a_independent`

审核时间：`2026-09-14T00:50:24+08:00`

## 冻结基线

- 执行 `git fetch origin --prune` 后，`refs/remotes/origin/integration/INT-M2-UNIFIED` 回读为 `853dee85067340e286eb37bc107047c8b488b44a`。
- 审核分支从该完整 SHA 创建；审核前工作树为空。
- A 前次裁决基线为 `a/A-FORMAL-DATA-REAUDIT-2026-09-13@ec3d38ad3d8fc254ec8b99fd94ee622783c48135`，本轮只复验其未关闭的五个人脸 Case。

## 当前私有包

- 文件：`a_reaudit_face_closure_2026-09-14_v4.zip`
- 大小：`30,046,167` bytes，与交接值一致。
- SHA-256：`b8eb950edf199cf2856706d6276b96715451227ce1ae08693e5ca37788e84fd6`，与交接值一致。
- ZIP：23 个成员（外层回执 1 + payload 22），逐成员 CRC 读取通过；无重复成员、加密成员、符号链接或不安全路径。
- 外层回执：22/22 payload 文件的精确集合、大小和 SHA-256 复算一致，0 错误。
- 内层回执：21/21 delta 管理文件的精确集合、大小和 SHA-256 复算一致，`formal_new_cases=0`。

专项命令：

```powershell
python scripts/validate_face_reaudit_closure_delta.py <private-extract>/payload/face_reaudit_closure_delta
```

结果：

```json
{"case_count": 5, "file_count": 21, "image_count": 10, "status": "passed"}
```

## 四段哈希链

上次发布版取自冻结旧人脸分包及重组后 SHA-256 为 `ecb8de1ec04dd8da900ef27661e61463f4c65294c165277b91f105f109c29967` 的 `a_reaudit_face_delta_2026-09-13_v2.zip`。其三个分片大小与 SHA-256 均复算匹配，重组整包大小与 SHA-256 匹配。

| 检查 | 匹配 |
|---|---:|
| 原始版字节 -> `verified_original_sha256` | 10/10 |
| 上次发布版字节 -> `previous_release_sha256` | 10/10 |
| 用户覆盖版字节 -> `user_overwrite_sha256` | 10/10 |
| 干净发布版字节 -> `clean_release.sha256` | 10/10 |
| 干净发布版 -> Case 图片引用 | 10/10 |

`020/img_01` 与 `026/img_02` 的 live incoming 文件已是手工处理版，不能当作原始字节。上述两项从保留的 `organized_review_2026-08-29` 原件备份复算；其哈希分别为 `cdd58428b71f4fbf04653310fd36ab23de93c70a01f0c37db358e3b52644cf7e` 和 `fb4680a2bc9fffd0c8706567549b549902fa6925a252bb9e28818c9f40b76d1e`，均与链中 `verified_original_sha256` 一致。私有绝对路径不写入 Git 审核产物。

## 原尺寸视觉检查

| Case / 图 | 尺寸 | 结果 |
|---|---:|---|
| `009/img_01` | 706 × 1090 | 主体单人近景；未见第三人、可识别文字或资料内容 |
| `009/img_02` | 2918 × 2436 | 主体单人近景；背景虚化且未见可识别第三人或文字 |
| `013/img_01` | 560 × 1027 | 主体单人近景；未见目标隐私问题 |
| `013/img_02` | 1325 × 1582 | 背景第三人已被实心遮挡；未见人脸或文字残留 |
| `017/img_01` | 1801 × 1970 | 主体面部近景；无相框人像、第三人或文字 |
| `017/img_02` | 1676 × 2277 | 主体面部近景；无相框人像、第三人或文字 |
| `020/img_01` | 1921 × 2634 | 制服无可识别机构文字；背景设备标签不可读 |
| `020/img_02` | 1688 × 2402 | 制服文字与资料区已出画或不可辨识；背景屏幕不可读 |
| `026/img_01` | 3072 × 4096 | 未见可识别第三人；背景屏幕内容不可读 |
| `026/img_02` | 1055 × 1610 | 主体单人近景；未见第三人或文字 |

10 张图均实际解码为 RGB PNG；未检出 EXIF、XMP、ICC 或文本块。`013/img_02` 与 `020/img_02` 的实心遮挡边缘明显，列为非阻塞数据偏差风险，并写入逐 Case 用途限制。

## 结论与未通过项

- 五个 Case 的前次目标隐私问题均关闭，决定均为 `APPROVED_WITH_RESTRICTIONS`。
- 未通过清单为 0 项。
- 五个 Case 继续为 `indeterminate/weak`；split 保持 `null`，`split_frozen=false`。
- 不自动修改正式 Manifest，不创建 PR，不合并 `main`，私有图片不进入 Git。

## 仓库门禁

- 首次误用基础解释器 `/path/to/python/python.exe` 时，`validate_dataset.py` 因缺少 `pydantic` 未启动；该次不计为数据校验结果，也未安装或修改环境。
- 改用仓库登记的 `/path/to/anaconda/envs/trustlens/python.exe` 后，`python scripts/validate_dataset.py data` 通过：12 Case、24 图、12 mask，0 errors、0 warnings。
- 同一登记解释器重跑本轮专项校验：5 Case、10 图、21 个 delta 管理文件，`status=passed`。
- `git lfs fsck`：OK。
- `git diff --check`：PASS。
