# 22例合成素材正式准入待审包

## ZIP 上传成功

- 文件：`synthetic_formal_material_review_2026-09-13_v1.zip`
- Google Drive： （私有分享链接已移除）
- 目录：比赛数据，父目录ID `[redacted]`
- 大小：50,785,853 bytes；136个成员
- SHA-256：`aafc5ad1fd22e8b6564980490eb10d0f2813ee2d0b8e620277929d1e88746a13`
- 上传前同名检查为空；上传success=true；回读名称、大小、父目录一致。未修改共享权限；未通过回读证明远端SHA一致，不作此声明。

包内22Case、29图片、7掩码、410合成评论。来源为既有全合成候选，不含隔离小红书图片、京东素材、模型权重或真实评论。源文件哈希、输出逐字节回读和ZIP CRC/全部payload比对通过。

## 审核范围

这是正式素材的准入准备，不是获准的正式提交包。每例包含Case、正文、评论、图片、对应掩码及原生产说明、REVIEW.md；根目录包含字节哈希回执、准入index、标签DRAFT与历史Manifest。

请逐例填写REVIEW.md：图文对应、制作方法/伪造说明、拟定标签及依据、评论行为证据、掩码目标/范围、许可依据及允许用途、独立审核人和含时区审核时间。历史manipulated标签只是提案，不把原轻量检查当正式独立审核。

当前DRAFT标签为indeterminate/weak，review=draft，未批准；掩码未转为独立像素金标准。历史Manifest中的split保留作追溯，当前准入index中split=null、split_frozen=false。正式新增0，许可仍待核实，不因都是合成图片而自动写team_owned。

正文存在显式全合成/操纵提示，盲测有标签泄漏；准入审核后还需另行准备去提示版本并冻结来源分组切分。全合成对照也不能支撑真实域正常促销误报率。

审核表修改后须另存新版本并重新闭合哈希。未代表用户向A发送消息；本记录仅提供可交接材料和建议审核范围。

## 本地入口

本地ZIP：`/path/to/workspace/private_intake/synthetic_formal_material_review_2026-09-13_v1.zip`

解包目录：`/path/to/workspace/private_intake/synthetic_formal_material_review_2026-09-13_v1`，逐例审核单位于 `cases/<sample_id>/REVIEW.md`。

构建器 `scripts/prepare_synthetic_material_review.py` 默认拒绝覆盖已有目录/ZIP；遇磁盘或IO失败可能留下不完整待审目录，不应交接，需检查并选择新版本路径。该工具不替代现有正式提交发布门禁。四项负向测试、Ruff及mypy通过。

独立回读ZIP验证135个receipt受管payload及22份draft标签均通过；receipt自身由外部ZIP SHA闭合。本轮集成全仓实际727 passed/1 xfailed（既定延期P2），全仓Ruff通过；不是正式模型效果指标。
