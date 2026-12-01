# 2026-10-11 数据审计

本轮读取共享主包及本地七个完整 ZIP；没有重新上传、恢复 DATA→CPU 接力、下载 owner-local 包或改变共享权限。历史上传回执和 A 接收审核与本轮本地复验分开记录。

## 实测完整性

| 完整 ZIP | 字节 | SHA-256 | Drive 文件 ID | 本轮本地结果 |
|---|---:|---|---|---|
| trustlens-server-dataset-20261009-v3-original-evidence.zip | 170850 | `6ec1ace46ce3e2f49d39a6a411b7a77365cc16808a752d1fdef56af92fc2431c` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-test.zip | 1435920 | `effd31636023ea07ff892aef94eff65fc224388f371c11a09ab6b544e061482b` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-validation.zip | 51210314 | `9b861a001eebcf0c705079afe8a861dfb85e73b826ecc835a4ced598415aa729` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-reference.zip | 113996200 | `378f30d7c8c6196f7f30a3eccf75645fb8688ef91d3773d8821274fb3447b116` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-unsplit.zip | 498130737 | `14e1cbfcb8be3e011e3238f5c2f81bb12a57aada16450ad4f2700e2de5c79bf7` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-train.zip | 1180490873 | `71aaf3ed7ad283ccb427606e6301fc61aaebcb74fc926dade87e503862461b2b` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |
| trustlens-server-dataset-20261009-v3-shareable.zip | 1846907503 | `e71deeb88743db9bfac7461e397a77dde6a602a7f84a11f10ab6f7455f0c1e2c` | `[redacted]` | 大小/哈希/CRC通过；不安全成员0 |

共享目录：比赛数据（私有分享链接已移除）。以上 ID 来自既有回执，本轮没有独立重新核验 Drive 权限或服务端内容哈希。A 在 `daf33b52c6b9824d6f02c22e907e6bd381bc1946` 的 `docs/reviews/20261011-a-server-dataset-pack-review.md` 记录了七包实际接收验证；这是独立历史证据，不冒充本轮下载。

主索引实际验证 3169 条、5447 个资产路径，0 error；755 warning 全为 CROSS_TASK_PARENT_LINK。唯一图像哈希1734，Pillow实际解码1734（PNG504/JPEG1230），失败0。共享主包与独立分包是替代读取方式，禁止相加计数。

## 标签与用途

| 范围 | 本轮结论 |
|---|---|
| 106 Case | 94 train 为无事实真值的开发输入；12 validation 为 weak / pipeline_smoke。共享包的106与代码默认12-case smoke清单是两个入口。 |
| Claim60 | proposed claim-type 仅限内部分类流程smoke；不等于真假标签，原 training_authorized=false 字段不改写。 |
| 评论1118 | unsplit/unlabeled，无真实性金标。 |
| 图像变体398、评论变体200 | 继承父链，不能增加独立样本数或冒充真实鉴伪评测。 |
| EMFD1102 | makeup_condition 辅助任务；110条test不构成鉴伪test。保留 noncommercial_research / not_contest_submission / not_formal_forgery_evaluation。 |
| 全部共享记录 | formal_metric_eligible=true 为0，没有blind_test。ready=true只表示读取就绪。 |

清单按split：train1044、validation322、test110、unsplit1518、reference175；按use：supervised_train942、evaluation_eligible220、pipeline_smoke610、unlabeled1222、reference175。标签统计为字段计数而非样本计数：proposed799、reviewed1102、indeterminate94、weak130、unlabeled1378。

## 未验证与服务器门槛

同任务 group/parent/input-SHA 门禁未报泄漏，但不证明近重复、来源独立或跨模态任务统计独立。未重新做全量感知近重复人工复核、上游授权真实性调查、owner-local1221条资产审计。历史4390本地总量不能替代本轮3169共享范围。已许可106Case不应回退为等待旧48例准入；也不恢复300Case固定扩样前置门槛。

正式指标仍需独立事实真值、与开发/父来源隔离的分区、预注册指标与弃权口径。Linux/服务器冷启动、模型哈希与许可复核、真实推理、长训与泛化、断点续训均未通过本轮验证。冻结Windows绝对路径合同不改成可移植宣称；可移植消费者只读取相对包路径。

复验命令（在完整Git检出根，Python3.11.15/Pillow12.3.0；依赖见 requirements-a.txt）：

```powershell
python scripts/server_dataset_tools.py validate --root "<SHARED_PACKAGE_ROOT>" --manifest master_index.jsonl
python docs/handoffs/server-dataset-pack-20261009/verify_whole_archives.py --manifest docs/handoffs/server-dataset-pack-20261009/whole_archive_transfer_manifest_20261011.json --downloads-root "<DOWNLOAD_ROOT>"
```

本轮原始命令/日志留在 `<WORKSPACE>/temp/final-review-20261011/`，见 evidence-index.json。早期审计脚本错误和命令参数错误日志保留；r1是新跑日志，不替换原始失败。没有将原始私有数据或运行产物放入Git/Git LFS。
