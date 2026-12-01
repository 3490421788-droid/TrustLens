# A-UPLOAD-01 上传安全设计规格

## 目标

在不改变既有 `POST /api/cases` JSON 快照合同的前提下，新增一个只接受经过安全校验的文件输入入口。上传内容是“不可信数据”，不能改变 Agent 指令、模型配置或工具白名单。

## 接口

```text
POST /api/cases/upload
Content-Type: multipart/form-data
```

两种互斥请求形态：

- ZIP 模式：一个 `.zip` 文件，根目录有 `case.json`，图片路径与 `Case.post.images[].path` 完全一致；
- 直接图片模式：`case_json` 表单字段和 1—6 个图片文件，文件名与 Case 图片路径完全一致，且不允许目录。

缺失、重复、额外或无法对应的文件都拒绝。上传成功只登记 Case，不自动启动模型分析。

## 校验顺序

1. 创建位于配置 `data_root` 内的唯一暂存目录，并拒绝 root/link/reparse point；
2. 限制上传文件数、单文件大小、总字节数和 Case JSON 大小；
3. 预扫描 ZIP 中央目录，拒绝路径别名、绝对路径、穿越、控制字符、保留设备名、重复路径、符号链接、特殊文件、加密 ZIP、未知压缩算法和高压缩比；
4. 手动解包到暂存目录，校验实际解压大小和 CRC/读取错误；
5. 解析并校验 Case 1.0；
6. 对图片做真实格式、扩展名、尺寸、像素、单帧、敏感 EXIF 和 Pillow 完整解码校验；敏感 EXIF 必须递归覆盖 Exif/GPS/Interop 子 IFD，子目录解析失败时拒绝；
7. 重新计算每张原始图片字节 SHA-256，并与 Case 声明值逐项比较；
8. 拒绝除 `case.json`、Case 引用图片和必要父目录之外的任何文件或目录；
9. 写入 `upload_manifest.json`，冻结 `case.json`、Manifest、全部图片及目录集合的字节快照；
10. 在目录 rename 前和 rename 后逐项复核完整文件集合与 SHA-256，再执行 SQLite commit；commit 成功后再做一次正式目录复核；
11. 数据库 flush、目录原子 rename、SQLite commit 和提交后完整性确认全部闭合后才返回 201。

## 事务所有权

- 正式目标为 `data_root/<case_id>`，已存在目录或数据库 Case 永不覆盖；
- 固定 claim 位于 `data_root` 之外的私有 `.trustlens-upload-claims` 目录，不能由 `/dataset` 静态接口读取；每个 Case 使用排他创建的 claim 目录，token 与状态指纹进入不可复用 marker 文件名；
- claim 状态迁移只原子 rename 当前 token/status 对应的精确 marker，清理只 unlink 精确 marker 后再删除空 claim 目录；检查后发生所有权切换时旧 marker 消失，旧事务不得覆盖或删除新 marker；
- 回滚只删除 token 仍匹配的本次目标，不删除预存目录、其他事务目录或 token 已改变的目录；
- 回滚前先将本次 claim 持久化为 `rollback_pending`；正式目录删除失败时保留该状态，下一次同 Case 请求在模型或入库前按所有权继续收口；
- commit 抛异常不直接推断失败，必须用独立数据库会话读取并比较完整规范化 Case；只有同 ID 且完整内容一致才确认本事务成功，同 ID 不同内容返回 `DATABASE_COMMIT_CONFLICT` 并只回滚本事务文件，未提交时才执行数据库和目录回滚，无法确认时保留现场并标记 `commit_unknown`；
- 成功 commit 后清理内部 claim，claim 清理失败只记录清理债务，不把已提交 Case 报告为失败；
- 图片原始字节不做 EXIF 旋转、RGB 转换、resize 或重编码，模型预处理仍由后续 Adapter 记录在 `transform_chain`。

## 稳定错误码

`UPLOAD_MODE_INVALID`、`UPLOAD_PATH_UNSAFE`、`UPLOAD_ARCHIVE_INVALID`、`UPLOAD_TYPE_MISMATCH`、`UPLOAD_LIMIT_EXCEEDED`、`UPLOAD_IMAGE_INVALID`、`IMAGE_PRIVACY_METADATA_DETECTED`、`UPLOAD_FILE_SET_MISMATCH`、`UPLOAD_INTEGRITY_MISMATCH`、`INPUT_HASH_MISMATCH`、`CASE_INVALID`、`CASE_STORAGE_ALREADY_EXISTS`、`UPLOAD_PUBLICATION_IN_PROGRESS`、`UPLOAD_CLEANUP_PENDING`、`UPLOAD_PUBLICATION_FAILED`、`DATABASE_COMMIT_FAILED`、`DATABASE_COMMIT_UNKNOWN`、`DATABASE_COMMIT_CONFLICT`、`UPLOAD_INTEGRITY_UNKNOWN`。

## 非目标

- 不在本任务中完成 OCR、视觉模型、评论模型或三链融合；
- 不提供实时爬虫、云端对象存储或大文件断点续传；
- 不把上传校验通过解释为内容真实或模型检测结论；
- 不覆盖服务器 standard、批量性能和训练数据规模验收。
