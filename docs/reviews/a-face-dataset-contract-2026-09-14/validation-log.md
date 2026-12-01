# 验证日志

被审提交：`a23c5b68509ee66cdecfada7d5fc7898b6421d45`

## 私有包与重建

- 外层 ZIP SHA-256：匹配 `e8b1f46721e142f0fbb4d6dc19285c0dafd9de9b0af0f9cd8a4081998a3bd294`。
- ZIP：85 成员；84 受管载荷；CRC 失败 0；重复成员 0；加密成员 0；符号链接 0；危险路径 0。
- 源 Case：40/40 在此前实际审核包中找到精确 SHA-256。
- 源到标准化语义核对：40/40；metadata 扩展迁移 Case：11。
- 冻结图片：96 个唯一 SHA-256，96/96 从此前已审私有包匹配并重建。
- 正向校验：40 Case、96 图、31 人物组；标准数据错误 0、警告 0、发布 blocker 0；正式新增 0；正式指标资格 false。

## 负向探针

```text
tests/test_a_face_dataset_contract_review_probes.py ....  [100%]
4 passed
```

四项分别证明当前实现错误接受：

1. 重算回执后的用途许可扩张；
2. 重算治理 sidecar 后的 Case 内容替换；
3. 重算 Case/Manifest/sidecar/receipt 后的图片替换；
4. 重算治理哈希后的 LF→CRLF 改写。

私有 ZIP、图片、原始路径和重建目录均未加入 Git/Git LFS。
