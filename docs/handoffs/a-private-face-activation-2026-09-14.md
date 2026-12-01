# A：单独 activation 准备提交复核

请以 B 本轮回传的单独 activation 完整提交 SHA 为基线定向复核。本轮不激活生产、不消费数据。

已批准申请 SHA：48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928；review_sha：a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f。仅精确有序 40 Case／96 图／31 人物组、internal_unlabeled_preparation。隐私、许可事实与 train split 不重审。

私有 ZIP 已上传成功并回读名称、3177 bytes、application/zip、比赛数据父目录：下载（私有分享链接已移除）。ZIP SHA-256：c0f7d08c3b3994667316360c13a443548e9f16fa222e2dc75b9827df50b1fe68；CRC 通过，四个成员（拟 registry、activation receipt、指南、外层 bundle receipt）。精确 Case 标识只在私有包内。

请核对：

1. proposed_registry.json 为 1812 bytes，UTF-8/LF SHA e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5；request_sha256、review_sha、版本及有序 Case 集合与已批准申请逐项一致。
2. 拟状态 APPROVED_RESTRICTED_CONSUMPTION 仅适用于拟 registry；purpose 不扩张，formal_metric_eligible/public_redistribution=false。没有实际消费或训练。
3. activation_receipt 为 PENDING_ACTIVATION_RECHECK，生产配置和 loader 与 7846a24fadfc3fd4bdbfa735efc35503eb47cb76 无 diff；生产规范化 SHA 49e65622991add53b0d5f2a82048d9657503d4b34297bac0f53d724d0d40b13e，仍 PENDING、consumer_authorized=false、空 Case 集合。
4. 准备工具拒绝未批准 SHA、范围/用途扩张和已存在输出；成功前精确成员及身份/字节复核，未调用 consume，无自动提升入口。使用已批准私有 request 在仓库外新目录重建并逐字节比较拟 registry。

本端专项 12 passed，全仓 890 passed／1 xfailed；正式 Manifest 新增 0，五项正式指标 blocked。请明确裁决本次 activation proposal；再核对通过前不得移动到生产、实际消费、训练、计算正式指标或公开分发。未创建 PR、未合并 main。
