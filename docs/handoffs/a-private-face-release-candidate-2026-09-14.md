# A 私有人脸落库候选工具审核清单

产品冻结：`integration/INT-M2-UNIFIED@bb36fcf7d7ee42491c57c124367726eac4932ec4`。本轮新增 `prepare_private_face_release.py` 与 prepare/verify 回归测试；后续交接记录提交不替代此完整产品 SHA。

前轮合同审核 `8a4c4f07c36b008f09974f0cb263414c8439fbe9` PASS/DONE保持，隐私、许可事实与 train split 不重审。本轮只审新复制/外层回执/复核工具，不能冒用前轮 PASS 自动放行新工具。

## ZIP 上传成功

文字交接 ZIP（私有分享链接已移除）：`a_private_face_release_candidate_2026-09-14_v1.zip`，10,371 bytes，SHA-256 `86f60e51348021614ab761e2d1a29ff0bb4e2ecb0106a9154eb2961345f4ecd8`。3 个成员：两份受管文字（candidate_receipt、README）及外层 bundle receipt，CRC通过。

上传前同名检查无匹配，上传后回读名称/大小/MIME/父目录一致，上传完成成功。未改共享权限。没有重传数百 MB 图片，也无源 Case 原文/私有人物信息或模型进入此 ZIP。

本端实际候选 40 Case/96 图/31 组，dataset179文件+外层回执=180。回执33,544bytes，SHA `d65c218e5d57651ca60c0a85e7400156f662e86e300444a4330a09c5f8aaa466`。A 复用前轮已完整重建的 prepared 根；不把补包 README/outer receipt 放进 candidate wrapper 或 dataset。

## 复跑与验收

```powershell
python -m scripts.prepare_private_face_release <前轮已重建prepared根> --output <新仓库外私有候选目录> --version face_restricted_release_candidate_2026-09-14_v1
python -m scripts.prepare_private_face_release <候选目录> --version face_restricted_release_candidate_2026-09-14_v1 --verify-only
python -m pytest tests/test_private_face_release.py -q -p no:cacheprovider
python -m pytest tests -q -p no:cacheprovider
python -m ruff check scripts/prepare_private_face_release.py tests/test_private_face_release.py
python -m ruff format --check scripts/prepare_private_face_release.py tests/test_private_face_release.py
git lfs fsck
```

本端全仓最终 `878 passed, 1 xfailed`，PYTHONUTF8=1 环境下无 warning；既有 GBK help 警告不是代码修复，本次只设置命令进程编码。新增14项回归，前轮39专项保持不变；Ruff/diff/LFS和总账通过。

1. 正向 40/96/31 重建及回执完整字节一致；dataset179精确成员，wrapper只允许dataset与candidate_receipt。所有governance与Case/图保持批准字节。
2. 复制只使用当次校验返回的owned bytes。独立注入修改源Case、图片、Manifest、governance、receipt，及目标或最终receipt修改，必须拒绝；失败目录不能按receipt存在放行，消费者必须重跑verify，不覆盖或复用失败目录。
3. verify完整重建回执，修改consumer/metric/review/version/files字段并重算自洽hash不能扩张边界；Case/图仍绑定Git独立冻结锚点。额外/缺失/链接/reparse/hardlink/特殊成员门禁继承冻结validator和wrapper检查，均需拒绝。
4. 已有目标不覆盖、源目标重叠及仓库内目标拒绝、版本名安全。新工具自身未独立审阅前不接入Agent CaseRepository或训练消费，保持consumer_authorized=false。
5. 输出仍private_release_candidate_pending_tool_review、indeterminate/weak、train冻结、requires_governance_sidecar=true、正式新增0、metricfalse、training_started=false。新工具PASS只证明复制/复核合同，不批准weak转真值，不授权之后任意可变路径读取。

请回传精确被审SHA、PASS/CHANGES_REQUESTED、新工具各负向门禁、真实40/96/31正向复制及回执字节结果。仅A分支报告；私有图不进Git/LFS，不创建PR、不合并main、不训练。
