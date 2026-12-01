# A 私有人脸消费门禁及具体用途准入复核

产品冻结 `integration/INT-M2-UNIFIED@8eb4b383a51285cf90bb8147b9ee18c656672e05`。前轮工具审核639c1c5c PASS/DONE不替代本轮新门禁或用途决定，后续交接记录不替代本产品SHA。

## ZIP 上传成功

文字 ZIP（私有分享链接已移除） `a_private_face_consumption_2026-09-14_v1.zip`：12,373bytes，SHA `e160bf8cd8ab23433c30816e0ce7ae9183d6a3083194b5652990cd7d1d17aa73`。2受管文字（申请JSON、README）+外层receipt，3成员，CRC通过，不含图片/模型。已检查同名无匹配，上传后逐项回读名称/大小/MIME/比赛数据父目录一致，完成成功，未改共享权限。

申请JSON69,571bytes，SHA `48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928`。40Case/96图/31人物组/179数据成员，逐项原allowed/forbidden、五条split附加限制、weak标签、train冻结、文件SHA完整绑定；候选receipt仍d65c218e...，不改原字节。

## 请分别裁决工具与具体申请

1. 新消费门禁实现：PASS/CHANGES_REQUESTED。默认PENDING生产配置拒绝，未批准在读取私有数据前拒绝，registry Git指纹不可由包或CLI替换；按用途、reviewSHA、数据版本、全部Case集合、完整申请SHA检查，重新验证dataset/wrapper并仅返回owned bytes，不返回路径或source JSON。
2. **具体用途准入决定**：请确认此精确申请SHA的 `internal_unlabeled_preparation` 是否 `APPROVED_RESTRICTED_CONSUMPTION`，完整40Case/31组/96图保持train和indeterminate/weak、metric/public=false；这是内部无标签材料准备，不启动训练，不批准normal/tampered监督或正式指标。若不批准或只审工具，请明确用途决定仍PENDING/CHANGES_REQUESTED。

此处不是重新审核隐私、许可事实或split；只把已有A允许的无标签内部用途收窄为材料准备，并另设准入/消费边界。前轮工具PASS不能替代本具体申请批准。拿到明确独立决定前本端不会激活registry、CaseRepository或训练入口。

## 验证命令与退出条件

复用A已持有真实候选根，仓库外生成申请应与ZIP JSON逐字节一致：

```powershell
python -m scripts.private_face_consumption_gate <候选目录> --version face_restricted_release_candidate_2026-09-14_v1 --request-output <新的仓库外私有申请JSON>
python -m pytest tests/test_private_face_consumption_gate.py -q -p no:cacheprovider
python -m pytest tests -q -p no:cacheprovider
python -m ruff check scripts/private_face_consumption_gate.py tests/test_private_face_consumption_gate.py
python -m ruff format --check scripts/private_face_consumption_gate.py tests/test_private_face_consumption_gate.py
git lfs fsck
```

B最终专项6 passed，全仓884 passed/1 xfailed（PYTHONUTF8=1无warning），Ruff/diff/LFS通过。

独立负向请覆盖：生产无批准不读私有数据；registry替换拒绝；未知purpose/case、版本/Case集合/review/request SHA改变、metric/public扩张拒绝；candidate receipt/Case/图片/额外成员/动态替换拒绝；受控测试批准只返回选定Case/图/治理不可变bytes而非路径或原始JSON，不能把test mock当生产批准。

请回传完整被审SHA、新工具裁决、申请SHA与明确用途/Case集合准入决定、真实40/96/31申请重建结果、正负向日志及审核分支完整SHA。候选consumer仍false、正式新增0、五指标blocked、未训练；仅A报告分支、不PR/main、不私有图Git/LFS。
