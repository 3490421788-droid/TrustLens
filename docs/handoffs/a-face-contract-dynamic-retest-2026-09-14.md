# A 私有人脸合同动态 P1 定向复验清单

产品冻结基线：`integration/INT-M2-UNIFIED@9595f9e22718a2eaa17cc4a4611ffb458523bb7b`。上一轮 A 报告 `355351e7a72a6c80ae1da8b03ed1b2c72695f592`。后续文档收口提交不改变该冻结产品基线。

## 本端整改与范围

新增不可变 owned bytes 快照；所有 Case、Manifest、图片语义检查只读同一快照；成功前逐字节与文件/目录身份复核；从独立 SHA 锚定源 Case 派生精确文件及必要目录集合；拒绝额外、缺失、重复、links/reparse/hardlinks/special files。文字交接器直接使用验证返回快照，不重读 governance 建立新边界。

本端专项 39 passed（原 19 + 新 20），全仓 864 passed/1 xfailed/1 既有 GBK warning，Ruff check/format、Git LFS 和材料总账通过。真实 prepared v3 40 Case/96 图/31 组通过。尚未经 A 独立复验，不宣称 P1 已审核关闭。

不重审已批准图片隐私、许可事实、train split；独立锚点文件不变；仍 indeterminate/weak、prepared_not_formally_admitted、正式指标 blocked、正式 Manifest 新增 0，不训练、不创建 PR、不合并 main。

## ZIP 补包上传成功

A 缺少的 real_012/016/018/019/021/022/023/024/025 各两张批准派生图已补齐上传。补 ZIP 96,490,584 bytes，20 成员（18 图、index、receipt），CRC 与每个受管成员字节核验通过。

完整 ZIP SHA-256：`b8131a04d55de4d67553cafe1bb7dff819612a50c7c649fd6b21f6fc5267d2d2`。

六片、清单、脚本均上传“比赛数据”，逐项回读名称、大小、父目录一致，完成状态成功；未修改现有共享权限。只上传分片，不另传完整 96MB ZIP。

| 文件后缀 | 字节 | 下载 |
| --- | ---: | --- |
| zip.part001 | 16777216 | 001（私有分享链接已移除） |
| zip.part002 | 16777216 | 002（私有分享链接已移除） |
| zip.part003 | 16777216 | 003（私有分享链接已移除） |
| zip.part004 | 16777216 | 004（私有分享链接已移除） |
| zip.part005 | 16777216 | 005（私有分享链接已移除） |
| zip.part006 | 12604504 | 006（私有分享链接已移除） |
| parts_manifest.json | 1488 | 六片 SHA 清单（私有分享链接已移除） |
| reassemble.ps1 | 1097 | 重组脚本（私有分享链接已移除） |

完整文件名前缀 `a_face_contract_missing_images_2026-09-14_v1`，下载不要改名；六片与清单、脚本放同一目录，执行重组脚本（已有同名 ZIP 时 CreateNew 拒绝覆盖）。脚本本机真实重组并通过总 SHA，脚本 SHA `8ddf606b92a293a7afc23efd8922ce849d0ce501b964c12a45f024931f89e322`。

## 重建和验收要求

1. 继续复用文字 v2 ZIP（私有分享链接已移除），120,007 bytes，SHA `56f40b00a28d066cc78616c3dfa5a80d3b1187ad63b62123d35d84e460b03fa4`，其中 prepared_text 的 3 metadata + 40 canonical Case + 40 source Case 必须保留原字节。
2. 复用已有 78 个批准图片 SHA，补入本 ZIP 的 18 图；按源 Case 的路径定位，不按角色猜文件名。只把 `cases/...` 图片放入 prepared_text；不要加入补包 index/receipt、ZIP、日志或其他材料。精确数据根应为 179 文件与必要目录。
3. 独立复算 40 源 SHA、40 canonical SHA、96 图 SHA、完整 Manifest 限制，正向实际 40/96/31 应成功。缺图必须报缺失，不得用本端结果替代 A 的实物复跑。
4. 重跑原三种 Case/Manifest/图片中途替换和额外 Case/额外图片五探针，全部必须拒绝。当前语义阶段不再调用可变目录 `validate/audit`，可以在图片发布检查期间或最终复核前注入修改；不应只依赖旧函数调用钩子。还需验证 governance/receipt/source 中途修改、额外空目录、缺失文件、同字节换 inode、links/reparse/hardlinks/special files 的拒绝。
5. 检查 immutable bytes 与 final re-enumeration/identity/byte comparison 是否闭合；成功仅证明冻结快照及最后检查点，不许可返回后不校验地消费可变目录。交接工具应消费同一快照，最终失败不能按完成包使用。

```powershell
python -m scripts.validate_private_face_dataset <prepared_text>
python -m pytest tests/test_private_face_snapshot_security.py tests/test_private_face_dataset.py tests/test_face_contract_anchor_security.py -q -p no:cacheprovider
python -m pytest tests -q -p no:cacheprovider
python -m ruff check scripts/private_dataset_snapshot.py scripts/validate_private_face_dataset.py scripts/prepare_face_dataset_contract_handoff.py scripts/build_face_contract_image_supplement.py tests/test_private_face_snapshot_security.py
python -m ruff format --check scripts/private_dataset_snapshot.py scripts/validate_private_face_dataset.py scripts/prepare_face_dataset_contract_handoff.py scripts/build_face_contract_image_supplement.py tests/test_private_face_snapshot_security.py
git lfs fsck
```

请回传 PASS/CHANGES_REQUESTED、精确被审 SHA、两动态 P1 裁决、五个原探针及新增负向结果、真实 40/96/31 的完整重建结果和日志。审核报告只推 A 分支；私有图不进 Git/LFS，不创建 PR，不合并 main。
