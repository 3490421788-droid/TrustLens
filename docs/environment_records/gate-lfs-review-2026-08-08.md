# GATE-LFS 跨机复核记录（2026-08-08）

## A 电脑复核结果

- Git LFS：`3.7.1`
- Git：`2.54.0.windows.1`
- B 冻结提交：`b/B-DATA-60@f455e01e7d7dbfa7e5e64fc1a8a858f646670f07`
- 门禁范围 LFS 文件：37 个（36 PNG、1 JPG）
- `.gitattributes` / LFS filter：路径匹配正常
- 工作树文件：37/37 均为真实文件，不是 LFS 指针文本
- LFS OID 与逐文件实际 SHA-256：37/37 一致
- `python scripts/validate_dataset.py data`：`status=passed`
  - 12 records
  - 12 schema cases
  - 24 images
  - 12 masks
  - 0 errors、0 warnings
- 本机 `data/dataset_manifest.jsonl` SHA-256：
  `18bda86c88fbb597f688f1ee57511195deb486af288c40afa0198d887c0040b3`
- 提交包：12 个样本、61 个文件
- 提交 ZIP SHA-256：
  `42b0f728e76ef5c586e6e296a6761083f6437d68823a61e3d8d1216e076c96d5`

## 范围说明

本次验证针对 B-DATA-00 的 37 个正式 Case/联系表 LFS 文件。B-DATA-60 提交中另有
5 个 DATA-60 扩展源素材对象不属于本门禁的 37 文件范围，也不进入本次 12 Case
提交包；它们不影响本记录的 Case、Manifest 和提交包验收。

## 结论

第二台电脑（成员 A 电脑）已基于 B 的冻结提交完成拉取后的非指针检查、完整 Case
校验、逐文件 SHA-256/OID 对照和提交包复核。`GATE-LFS` 验收通过，状态可更新为
`DONE`。

本记录未创建 PR、未合并 `main`、未修改 B 分支。
