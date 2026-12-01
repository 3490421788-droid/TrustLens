# 历史产品24组正式准入待审包：上传成功

历史24个产品来源组已补成24个候选Case，66张原图逐一读取、解码并核验登记SHA-256与大小，累计267,092,574bytes。历史A仅批准其作为私有包装/OCR候选；本轮补包不自动将其标为normal、真实产品或功效真值，正式Manifest新增0。

## 四份完整Case分组包

| 文件 | Case | bytes | SHA-256 | Drive ID |
|---|---:|---:|---|---|
| old_product_formal_review_2026-09-13_v1_part1.zip | 6 | 70,460,319 | `db2b906512083befc4f5842dea76c9b18de53b5986a6c81ad25427438c6f258a` | `1DDlF9-h08T7hKP295oyjc4joSUV-eTh9` |
| old_product_formal_review_2026-09-13_v1_part2.zip | 8 | 71,582,040 | `dc357ab42f3a6cdc804c242eaebb134ba917a65ba998d5a4fd244fe68225a880` | `1LVuyIKIHuJXRbytVOwyW6CclqwAACLdZ` |
| old_product_formal_review_2026-09-13_v1_part3.zip | 5 | 61,617,055 | `860e94fbb68907fcb1fa4c7dd89e05a4cdc484a3cef7e84465609b2411326578` | `1OKDu6XIrTCWInkjeM-RR3gjcypEz_WPF` |
| old_product_formal_review_2026-09-13_v1_part4.zip | 5 | 63,333,127 | `e25ddf4e01460b8835e9573a0d162a4d0ed41f4cce225d5501b08a8d34fcff44` | `1TheY8sBzvfBS-Yt13JhDfVhAf1HK49o_` |

上传前四个同名搜索均为空；上传success=true，上传后逐包回读名称、`application/zip`、大小和父目录“比赛数据”一致。未修改共享权限，权限可见性为access_not_verified；不把元数据回读表述为远端字节SHA复算。

每个part包含完整Case，不需要二进制拼接。`source_028`与`source_041`因可能共享实物而放在同一split约束簇，不跨包拆开。本地ZIP位于 `/path/to/workspace/private_intake/`，解包证据位于 `/path/to/workspace/private_intake/old_product_formal_review_2026-09-13_v1`。

## 包内处理与审核边界

每个Case包含原始JPEG、当前case.json、historical_case.json、source_registry.json和REVIEW.md；根目录含66图库存、准入index、历史审核依据和哈希回执。原图保留EXIF用于A私有核验拍摄/编辑史，因此本包不是公开发布包；正式使用前须制作去元数据派生物并闭合转换链。

旧登记Case正文存在历史乱码，原样保存在historical_case.json；当前case.json仅改为团队中性说明：“包装外观仅供包装与OCR核验，图片不证明产品真伪、宣传内容或产品功效”。图片原字节和角色映射未修改。

A须逐Case核对拍摄者/来源授权、原相机滤镜及后期史、多图/跨组是否同一实物、包装OCR内容、类别边界、可支持标签、允许用途、独立审核人与含时区时间。`source_032`为皮肤护理敷料，须明确类别；`source_041`不可按外观断言与028同一实物，但两组保持同split。

ZIP CRC、成员集合及逐文件载荷回读通过；各包小于100MiB。私有构建器为仓库外 `/path/to/workspace/private_intake/build_old_product_review_2026_09_13.py`，不进入Git。原图、EXIF、审核后私有载荷不得进入Git/Git LFS。

Python技能用于逐文件早失败、Case校验和确定性分包；Drive技能用于同名检查、上传及元数据回读。未代表用户向A发送消息，未创建PR、未合并main，服务器与既定延期P2未动。
