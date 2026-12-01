# 首批商品页来源补全与辅助用途降级

## 状态边界

用户确认41组商品图均未保留URL，找回成本过高；项目决定优先使用来源信息完整的素材，这批仅作内部定性辅助参考。不得猜测或补造URL。v2决策包已上传Google Drive“比赛数据”并完成名称、大小和父目录回读；它不是A正式准入审核包，其中没有任何图片进入正式Manifest。

## 已核对库存

- 41 个商品组、62 张 PNG，均与本地 intake manifest 的路径、大小、SHA-256 和解码结果一致。
- 38 个商品组、59 张商品图标记为 `external_limited`，仅作内部定性辅助参考。
- 2 张聊天截图仅保留为传播上下文，不作为商品外观 Case。
- 1 张 `product_035_01.png` 仅 21×3 像素，保持隔离。

## 用途决定

实际表格文件名为 `product_page_source_confirmation.csv`。v2已将41组的URL统一登记为 `not_retained`，来源平台和保存时间为 `unknown`；59张商品图的四项许可均设为false，不用于训练、正式比赛测试、比赛展示或公开再分发。2张聊天截图和1张异常图继续隔离。

不再要求用户补填41行，也不把找回URL作为项目阻塞项。正式Case只从来源、授权和标签信息完整的其他素材中选择。将来若取得新的来源和许可证明，必须另建版本并重新走A准入审核，不能修改本次历史决定。

## 本地与 Drive 回执

- 本地 ZIP：`/path/to/workspace/private_intake/product_page_source_completion_2026-09-13_v1.zip`
- 本地解包目录：`/path/to/workspace/private_intake/product_page_source_completion_2026-09-13_v1`
- 大小：`36838578` bytes
- 成员：`66`
- SHA-256：`3c20dcc808152290ca17e385f5ee9369b2b2a5f79cdd76781142949234f99083`
- Drive 文件 ID：`1O7568X8IfpbZm6lC98gVkVeTgIWpEbG_`
- 上传状态：`uploaded_metadata_readback`
- 权限：未修改；当前流程未验证可见性范围

v2决策回执：

- 本地 ZIP：`/path/to/workspace/private_intake/product_page_source_completion_2026-09-13_v2.zip`
- 本地表格：`/path/to/workspace/private_intake/product_page_source_completion_2026-09-13_v2/product_page_source_confirmation.csv`
- 大小：`36838961` bytes；成员：`66`
- SHA-256：`5cfe56aaf202370cff30107d5fc8ab22c1ca8ed090c289617de990e40ff75132`
- Drive 文件 ID：`1GLoEolEVnigNEDkCGG51I1x1UYwCYde4`
- 上传状态：名称、MIME、大小和父目录回读一致；未修改权限

私有图片、填写表和回传包不得进入 Git/Git LFS。回传时使用新版本文件名，保留本包 SHA-256 作为父链。
