# 正式数据本地整改第二轮

用户要求：全部整改完成后再交A；先列出用户待补，再修复本端问题。本轮无新审核ZIP上传/发送，没有要求A提前复审。此前合成v3已上传的历史事实不改写；新产物只在仓库外本地准备。

## 用户输入

[逐项说明与范围](../handoffs/user-remediation-inputs-2026-09-13.md)已提供；私有可填副本为 `/path/to/workspace/private_intake/用户待补事实_2026-09-13.md`。已有用途同意不重复索取。只需要原拍摄者/权利关系、编辑史、同人/同实物关系、指定问题图隐私、评论行为/活动依据及有则补充的授权/制作附件。9评论商品链接与4HEIC原件本端已恢复，不再要求用户重复寻找或上传。无法确认可保留未知或撤出本期。

## 实际完成

| 问题 | 本端整改结果 | 本地最终候选 |
|---|---|---|
| 历史产品JPEG元数据 | 24Case/66图重新派生干净RGB PNG，按EXIF显示方向记录转换，RGB显示像素回读相等；Case与Manifest同时绑定原图和派生哈希；028/041同group | old_product_metadata_remediation_2026-09-13_v3 |
| 历史001/015 HEIC解码 | 2组4原件SHA/大小实际重算，四张全部解码，去元数据派生及输入/输出/像素哈希链登记 | heif_decode_remediation_2026-09-13_v1 |
| Image2.5仅源资产非Case | 8源组变为8完整候选Case/16图/8mask，原图变体及mask锁同组，生产Manifest字节与哈希保留；exact_model_id原值不倒填 | image25_case_remediation_2026-09-13_v2 |
| 评论C03缺失策略 | 12缺时间、96缺购买状态的ID单独列入对应分析排除，保持null/not_collected，不插补、不判真 | comment_partition_remediation_2026-09-13_v2/evidence.json |
| 评论C04原始分割 | 同字节原始SHA绑定、逐ID和规范化内容/排除哈希验证，835候选+15排除恰好覆盖850原始行，不公开昵称/正文 | 同上 |
| 评论C01商品级URL | 从原始source_url恢复全部9商品级链接；Tmall业务id保留，只移除跟踪/片段，重复id或无产品id拒绝 | 同上；许可部分仍待复核 |

所有目录位于 `/path/to/workspace/private_intake/`。脚本遇已有输出拒绝覆盖，输入/路径/哈希检查在发布前完成；IO失败可能留下不完整目录，需验回执后才能交接。历史产品v2曾漏Manifest派生哈希，完整验证明确失败，已在v3修正，v2不作为最终候选。Image2.5 v1为中间构建，v2使用实际打包时间；历史及中间目录保留不删除。

## 解码环境与复跑

按[pillow-heif官方安装说明](https://pillow-heif.readthedocs.io/en/latest/installation.html)及[注册接口](https://pillow-heif.readthedocs.io/en/stable/pillow-plugin.html)，独立安装pillow-heif==1.7.0预编译wheel到 `/path/to/workspace/environment/heif_decoder_1_7_0`，不修改trustlens训练环境，不写运行依赖到仓库。安装回执为同级 `heif_decoder_1_7_0_install_report.json`。PNG链保证解码后的8bit RGB显示像素，不宣称与原HDR/压缩字节相同。

实现入口：`scripts/prepare_metadata_remediation.py`、`scripts/prepare_heif_decode_evidence.py`、`scripts/prepare_image25_case_remediation.py`、`scripts/prepare_comment_partition_evidence.py`，各CLI `--help` 可复跑到新的私有输出版本。未重做图片视觉内容；人脸第三方背景遮挡等待用户具体范围。

## 尚未完成与版本门禁

用户事实补全、人脸第三方背景和五组原尺寸隐私确认/整改、跨批人物关系、独立真值、许可逐来源复核、最终split冻结仍未完成。所有新Case为draft/weak/indeterminate，train只是统一占位，不是冻结或允许使用。新mask仍Evidence，既不是像素金标准，也不支持正式效果指标。新HEIC链尚未自动替换旧人脸Case，不将能解码当隐私问题已关闭。

原始素材总库存不变，正式Manifest新增0，没有训练、正式测试、展示或公开再分发。总账单独绑定四个本地整改回执及SHA，`--private-root`会验证回执和受管文件全量字节；不把本地候选写成上传完成或A已批准。

本轮实测全仓789passed/1xfailed（原延期P2），14新增专项通过；全仓Ruff、五实现文件mypy通过。产品与Image2.5数据/GT上下文均无错误，批准数仍0；本地四回执/受管文件及冻结原图库审计验证通过。记录仅本地提交，尚不推送或交A。
