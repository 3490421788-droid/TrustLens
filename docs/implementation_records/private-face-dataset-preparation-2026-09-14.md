# 私有人脸准入数据准备与治理门禁

状态REVIEW，尚非正式落库。当前完整私有根 `/path/to/workspace/private_intake/face_restricted_dataset_prepared_2026-09-14_v2`：40 Case、96图、31人物组，139文件共318,322,224 bytes。所有图片从A已审发布覆盖复制，输入SHA及复制前后字节核验，未修改源图，不携带敏感原始JPG补包。

`python -m scripts.prepare_private_face_dataset` 标准化Case：11个带整改扩展metadata的Case将已知三个扩展原值移入治理case_provenance，不删除处理史，不伪造为当前待审。保留原始selected source Case SHA及canonical Case SHA，原文/评论/角色/图引用不改。manifest列出active CaseImage SHA以满足既有合同，不将隐私派生描述成相机原件，原始链仍以此前A包为准。

治理sidecar嵌入精确冻结plan v2，全部indeterminate/weak、train冻结、formal_metric_eligible=false、formal_admission=false。五个split附加限制与原allowed/forbidden同时保留，必须取更窄边界，不扩张用途。Manifest为私有准备副本，仓库正式Manifest不修改。

`python -m scripts.validate_private_face_dataset <root>` 从A三轮CSV确定性重建冻结plan，与sidecar精确比较；检查回执/manifest/Case哈希、40Case集合/31人物组、train/弱标签/无mask/无正式指标、标准数据门禁及递归图片发布门禁。实际v2通过，无标准数据错误/警告。准备门禁通过不是正式GT批准；无模型训练或Run，正式指标readiness五项仍blocked。

失败v1保留并标注VALIDATION_FAILED：Windows把Case写成CRLF，而预期hash为LF。修复为Case UTF-8/LF后新建v2，不覆盖审核原文件；其他文本保留实际冻结字节，解压不得自动换行规范化。v1不可使用，两个准备目录均未删除。

新合同补包为文字证据（prepared manifest/governance/receipt+40 canonical Case+40 source Case+README），不含图片，不得写成完整数据ZIP。A应复用此前已审图按SHA重建，运行上述独立门禁并审查新工具负向场景；不重新要求原图、隐私或split批准。正式准入另走受控提交/数据GT门禁，不能自动DONE。

专项私有准备与readiness9 passed；最终全仓831 passed/1 xfailed/1 warning，Ruff通过。xfail为延期P2，warning为既有Windows GBK help子进程读取；不影响本次准备门禁，不宣称已经修复。文字合同补包已上传回读84,202 bytes，SHA e8b1f46721e142f0fbb4d6dc19285c0dafd9de9b0af0f9cd8a4081998a3bd294，Drive ID1DAxR_ch_SECMVf0-3s4Vm3I220U_KJqS；不含图片，不是完整数据ZIP，正式落库仍待新合同独立复核。
