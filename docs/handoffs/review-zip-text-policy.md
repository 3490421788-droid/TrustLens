# 代码审阅 ZIP 文本与哈希策略

A 在 `5df3372a24193debb0bc6ebd423f4c698d47d4e3` 确认两份 Adapter 复验 ZIP 的仓库文本载荷按 LF 规范化后与冻结仓库一致；此为非阻塞备注，不撤销 PASS。

后续代码审阅包采用显式策略，不再把经过文本规范化的载荷称为“逐字节 Git blob 复制”：

- 仓库输入：完整冻结 SHA 的 `git cat-file blob SHA:path` 原始字节，不读取工作树，也不应用 checkout/autocrlf 过滤器。
- 当前文本白名单 `.py`、`.md`：严格 UTF-8 解码，只将 CRLF 改为 LF，再 UTF-8 编码，登记 `utf8_crlf_to_lf_v1`。保留 BOM、孤立 CR、其余文字及是否存在末尾换行；不做自动格式化。编码错误直接拒绝。
- 其余载荷：原始字节不变，登记 `byte_preserving_v1`。任何扩展文本白名单都须明确登记策略。
- 包专用 README/manifest：登记 `origin=generated`、`generated_utf8_lf_v1`，不冒充根目录 README 或仓库文件。
- 每个仓库成员分别登记原始 `source_blob_sha256/source_blob_size_bytes`、转换策略和包内最终 `sha256/size_bytes`。成员哈希针对实际包内字节；源码一致性按登记的转换规则复算，不把源码哈希与载荷哈希混为一谈。
- 该策略仅用于代码审阅文本 ZIP，不允许对受限原图、真实 Run/Artifact、模型文件或已冻结数据做换行转换。

本机私有辅助构建脚本已更新到 manifest v2 策略。两份已上传并由 A 通过的历史 ZIP、manifest v1、大小及 SHA 均保持原样，不重建、不覆盖、不修改云端权限。新包必须另行冻结、命名与回读上传结果，不能用此约定声称历史 manifest 已有源 blob 哈希字段。
