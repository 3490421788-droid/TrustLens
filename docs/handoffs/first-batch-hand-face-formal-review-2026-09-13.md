# 第一批手拍产品与人脸素材：准入待审交接

## 三份 ZIP 上传成功

均位于 Google Drive“比赛数据”，父目录 `[redacted]`。上传前同名搜索为空，各包SHA/CRC/payload验证通过；上传success=true，回读名称、大小、父目录一致。未修改共享权限；未声明远端SHA回读验证。

| 文件 | 范围 | 大小bytes | Drive ID |
|---|---|---:|---|
| first_batch_hand_formal_review_2026-09-13_v1_part1.zip | 产品4Case/8图 | 63,428,523 | 1-JA8DuUCLYa1HAuDZ3Tj5QiL8oZQeJG2 |
| first_batch_hand_formal_review_2026-09-13_v1_part2.zip | 产品4Case/8图 | 59,725,871 | 1IzvQ92KT6x61Lk2m261ngbvydYxC9q9J |
| first_batch_face_formal_review_2026-09-13_v1.zip | 11人物组/13Case/42图 | 72,706,543 | 1y889mpwXwFZSMSL8s2ngsMkjM4cL2x8D |

SHA-256：

- 产品part1：`a2ee0b033fcf35ebd66a013c940babe0a1ce96fbbd050f06dd9c7b6ff4b95f1b`
- 产品part2：`aceff1724ad2c195e75e94f518a330a2317f31c9d199e2d3e3d49dc39fbc8cf2`
- 人脸：`505dbe3fc6e7cc32557474869d4245961fc17e11d00bd690489f3d19bfe35cd1`

产品part1（私有分享链接已移除）、产品part2（私有分享链接已移除）、人脸包（私有分享链接已移除）。

原产品8Case ZIP为123,152,705bytes，SHA `db166a80c92964d02d937b729cf760d62ffc54de6d77d56b3431aa172ea15528`，因当前上传入口100MiB限制在调用前返回413，未上传成功；改为两个完整Case分组包，各31成员，不是须拼接的二进制分卷。原ZIP保留在本地。人脸包106成员。

## 核验与有效状态

实际核验产品16HEIC原图/16PNG派生图、人脸42JPEG原图/42PNG派生图哈希，闭合现有Case及transform记录；PNG通过当前共用发布图片安全检查。没有重新转换、裁剪、缩放或修图；没有将旧transform记录核验表述为独立证明上传前未编辑。原图未打包，各包只有对应去元数据PNG、正文、Case、来源/处理记录、审核单与回执，不含其他类型素材、评论或权重。与已隔离小红书原字节无命中，不等于自动获得许可或语义真值。

每例case.json仅重定位图片路径供该Case目录加载；historical_case.json保存旧路径记录，Case哈希会变化，图片字节不变。admission_index中的状态均draft、indeterminate/weak、formal_admission=false、split=null、split_frozen=false；旧train_only记录仅供追溯，不成为冻结切分。

产品既有本人拍摄确认允许内部训练、比赛测试、比赛展示，公开再分发未确认；仍须独立核验来源/编辑史、用途与标签。产品照片不证明产品真伪或功效。

用户本轮补充人脸为手拍。既有记录允许内部训练/比赛测试，未包含比赛展示；手拍不替代被摄者授权，展示/公开再分发不能自动扩大。人物02/10因6图限制拆分，全部同人物必须同split；妆前妆后不自动作为篡改或产品功效金标准。

## 独立审核动作

- 产品：逐例填写 `cases/<sample_id>/REVIEW.md`，核查原相机美颜/滤镜/后期史、两图对应、可支持标签及依据、来源许可、用途、审核人、含时区时间。
- 人脸：逐人物填写 `groups/<group_id>/REVIEW.md`，核查拍摄者与被摄者授权、原图编辑史、before/after顺序、隐私质量与可支持标签，比赛展示单独确认。
- 修改审核单另存新版本并重新闭合哈希；本轮未代表用户向A发送消息，不把上传成功当审核完成。

本地ZIP与解包目录均在 `/path/to/workspace/private_intake/`。这些私有图片/交接包不得进入Git/Git LFS。本轮Python技能组织早失败、哈希/路径门禁和确定性打包，Google Drive技能组织同名检查与元数据回读。没有正式Manifest新增、服务器/P2或风险阈值变更。
