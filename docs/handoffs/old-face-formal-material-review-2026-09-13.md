# 历史人脸待审材料：四份 ZIP 上传成功

补齐旧27来源组的27个候选Case、54张预选图片。78张原图均读取核验哈希与大小；其中24张备用原图列在original_inventory.json，保留本地，不重复装入待审ZIP。同一用户人物代号保持同包，27来源组对应20个用户人物代号，跨新旧批次身份映射尚未闭合。

## 上传回执

父目录为Google Drive“比赛数据” `[redacted]`。上传前同名搜索为空，各包本地SHA、ZIP CRC与载荷核验通过；上传success=true，上传后回读文件名、大小、父目录一致。未改变共享权限，不声明远端字节哈希核验。

| 包 | Case | bytes | 下载位置 |
|---|---:|---:|---|
| old_face_formal_review_2026-09-13_v1_part1.zip | 3 | 52,559,143 | Drive part1（私有分享链接已移除） |
| old_face_formal_review_2026-09-13_v1_part2.zip | 8 | 59,065,878 | Drive part2（私有分享链接已移除） |
| old_face_formal_review_2026-09-13_v1_part3.zip | 11 | 68,454,941 | Drive part3（私有分享链接已移除） |
| old_face_formal_review_2026-09-13_v1_part4.zip | 5 | 31,628,124 | Drive part4（私有分享链接已移除） |

SHA-256按part1至part4：

- `fd56adf64b0ec07f88604bef04a17eebde1313e794b9b3db1937c39935b6176d`
- `39e79cfb2d25d6fc06519dee8fac1ea34c5ae63f632480eef03e12dfcdc5cf79`
- `d3de6bab73a258f3db4d4cd8482a45b3b7d33fed646cfa0cf07c7a0f17a3e9da`
- `a0c6d0b22b46240cd36950fc2e75b3afdc254e5a9a9f61020f21b0ee89d372ee`

这些是独立完整Case分组包，不须二进制拼接。私有构建目录 `/path/to/workspace/private_intake/old_face_formal_review_2026-09-13_v1`；ZIP位于其父目录。图片、人物映射、原图库存和用户确认材料不进入Git/Git LFS。

## 仍需A处理，不得误报完成

依据历史A `a/A-REVIEW-B-DATA-REAL-01` 的 `docs/reviews/a-review-b-real-data-2026-09-07.md`（历史审查基线 `9176b65b0564366941c929ec86e818dcd553dcb3`）：013/017/021为CHANGES_REQUESTED，009/020/022/025/026为BLOCKED，余19组仅为private candidate许可范围。各Case审核单保留对应问题。本轮没有重新裁剪、遮挡、去元数据或完成隐私整改；问题图片只能用于私有复核，不获得发布资格。

历史R2缺Case已补齐，051根据已有用户确认设置before/after顺序。Case均通过Python结构校验、实际图片解码/哈希/已隔离原字节检查；这些技术检查不关闭历史隐私/语义问题。R1须核查原尺寸隐私及对应整改，被摄者授权、比赛展示许可、真假/修改标签仍须独立审阅。全部保持draft、indeterminate/weak、formal_admission=false、split未冻结，正式Manifest新增0。

Python技能用于早失败核验及可复跑打包，Drive技能用于同名检查、上传与元数据回读。未代表用户向A发送消息，未创建PR、未合并main，服务器与延期P2未动。
