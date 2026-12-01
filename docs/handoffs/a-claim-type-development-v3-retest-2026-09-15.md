# A：宣称类型开发冒烟 v3 定向复验

被审基础：A bb646c02ca2e1a662a75eb7e7124f01f95e62aed 的 CHANGES_REQUESTED。请以 B 最终回传的本轮完整提交 SHA 复验，不以分支最新、main 或历史 v2 替代。

## v3 开发集

文件 `claim_type_development_pipeline_smoke_60_2026-09-15_v3.jsonl`，60 行、94573 bytes，SHA-256 `3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140`。v3 使用不可覆盖 `xb` 新建；v1/v2 不修改、不作为新审核基线。

Google Drive“比赛数据”已上传成功并回读：下载（私有分享链接已移除），文件ID `11IXVspkdMEI8IfH7S-9QiFrOk2QDvngB`；上传前同名为空，回读名称、94573 bytes、`application/x-ndjson`及父目录一致，未修改共享权限。

请核对：五类为 `efficacy/absolute/time_bound/medical/endorsement`，技术路线、配置、生成器、校验器及盲测协议统一 `time_bound`；统计仍为10/10/10/17/10，7项 medical+endorsement，10项全零。所有 60 条明确 `development_pipeline_smoke`，`development_partition=development`、`split_proposal=null`、`split_frozen=false`，不再声称 test、可信validation、阈值选择或泛化指标。

每行已补：模板族 `shared_six_slot_claim_recipe_v1`；来源为团队创建、Codex桌面代理辅助的全合成文本，未复制外部正文；当前执行环境不暴露精确模型ID，字段如实为null并记录状态，不补造。成员B承担作者责任但不得自审标签。项目所有者已明确授权项目数据；允许用途仅独立批准后的内部监督训练管线冒烟、带合成披露的非指标比赛测试/演示；公开再分发false、合成披露必需。请明确裁决这些来源/许可字段是否足以冻结；若精确模型ID仍为必要阻塞，请保持不批准，不得由B猜值。

标签仍 `proposed_labels`，`approved_labels=null`、review=draft、training_authorized=false。前轮60条内容仅PASS_WITH_NOTES，不能自动升级；请对新SHA明确标签、来源许可和 `supervised_claim_type_training_smoke` 用途裁决。训练配置仍 disabled，模型资产/许可、runner和两条运行冒烟另行关闭。

## 隔离盲测

本端没有创建、查看或接收新的盲测正文、标签、分布或生成配方。新增 `claim_type_blind_test_protocol_v1.json`、`claim_type_blind_test_request_v1.json` 与失败关闭校验器，只建立角色与释放顺序：非训练开发者创建，独立审核人私下保管；模型/训练数据/阈值/预测命令冻结后只释放输入，B返回预测后仅由保管人一次评分，之后才出审计结果。test禁止训练、阈值、超参、早停和prompt修改。

请本轮只审核隔离协议，并私下建立盲测集合；**不要在回复、A Git分支、B可见Drive文件或开发日志中返回盲测正文/标签/分布/配方**。仅回传协议裁决及不可逆的集合ID/哈希承诺。若A本身作为独立保管人不合适，应指派另一非训练成员，盲测保持 `AWAITING_NON_DEVELOPER_BLIND_SET`。在训练/阈值冻结前不把盲测输入交B。

本端专项3 passed，盲测隔离协议独立校验passed；全仓894 passed/1 xfailed（短basetemp，91.61s），Ruff check/format、diff check、Git LFS及库存总账通过。本轮完整提交SHA由B最终回传。正式Manifest新增0；人脸内部无标签准备许可不扩张；不得启动训练、计算正式/盲测指标、公开分发或创建PR/合并main。
