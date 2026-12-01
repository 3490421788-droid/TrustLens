# A正式数据审核结果接收（2026-09-13）

## 冻结依据

已执行 `git fetch origin a/A-FORMAL-DATA-ADMISSION-2026-09-13`，FETCH_HEAD核对为 `f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0`，与用户回传一致。未合并A整分支，避免覆盖本端后续治理、工具和导航修改；原审核报告与完成表保留在该远端冻结提交。

- [A四域汇总](https://github.com/3490421788-droid/competition-of-loreal/blob/f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0/docs/reviews/a-formal-data-admission-summary-2026-09-13.md)
- [产品专项](https://github.com/3490421788-droid/competition-of-loreal/blob/f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0/docs/reviews/a-formal-product-admission-2026-09-13.md)
- [合成/Image2.5专项](https://github.com/3490421788-droid/competition-of-loreal/blob/f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0/docs/reviews/a-formal-data-admission-synthetic-image25-2026-09-13.md)
- [回传ZIP回执](https://github.com/3490421788-droid/competition-of-loreal/blob/f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0/docs/handoffs/a-formal-data-admission-return-2026-09-13.md)

本端已阅读以上报告；本次未下载ZIP、未独立重算ZIP哈希、未回读Drive元数据或逐行验证完成表。上传成功及CRC是A报告事实，不写成本端复跑。

## 已收到的裁决

| 域 | A裁决 | 本端边界 |
|---|---|---|
| 产品 | 8个手拍APPROVED_WITH_RESTRICTIONS；24个历史产品CHANGES_REQUESTED | 仅8个可进入下一步受限落库验证，尚未实际新增Manifest |
| 人脸 | 35个CHANGES_REQUESTED、5个BLOCKED | 不批准标签或展示；历史009/020/022/025/026仍阻塞 |
| 合成/Image2.5 | 22 Case及8源资产组全部CHANGES_REQUESTED | 私有审核/整改范围；不准入训练、正式测试或展示 |
| 评论 | 9产品组/835候选全部BLOCKED | 缺许可及独立真实性依据，不启动正式训练、阈值校准或真实FPR |

总体CHANGES_REQUESTED。数据治理总账当前仍记录候选库存和交付包；本接收记录覆盖旧看板中的“等待A审核”描述，但不把审核结论直接转换成formally_admitted计数。完成表/批次映射回传验证及机器状态同步仍待执行；旧queued字段不再表示A尚未审阅。

## 8个产品Case的精确限制

`case_candidate_gd_product_01`至`_08`，继承`gd_hand_product_01`至`_08`，全部固定train；标签indeterminate、证据weak。仅内部OCR/定性训练、比赛测试及比赛现场/视频/PPT展示，不得公开再分发。不能作为normal/tampered、产品真伪或功效真值，不用于正式效果指标或真实域泛化结论。

原HEIC未在A审核包内，本次原始字节不属独立复算事实。正式落库需记录真实created_by_role并证明与审核A不同，否则降级CHANGES_REQUESTED。不能猜测制作者身份、补造授权或把完成表直接当Manifest。

## 后续优先顺序（尚未执行）

1. 验证回传ZIP和逐项裁决、批次映射；同步机器审核状态，保留现有私有包和冻结哈希。
2. 核实8产品制作者独立性，准备受限Case/Manifest增量，运行数据、GroundTruth、用途和split门禁；全部闭合后才计实际准入。
3. 本端可独立整改：合成包Manifest路径从失效selected_cases对应到实际cases，另建去显式合成提示的盲测候选版本，保持父子/任务同源约束；历史产品新建去元数据派生链。不得覆盖原审核包，许可/标签批准仍另审。
4. 外部证据阻塞：历史产品授权、人脸隐私/授权与标签、合成用途许可、Image2.5正式Case及独立真值、评论平台许可/行为依据。无证据不以推断放行；exact_model_id=null不倒填。

本次仅接收、核对和记账；未启动上述整改或训练。原“暂停等待A”已达到等待条件，接下来应按明确整改队列推进，而不是重复等待同批审核。服务器及延期P2仍不在范围。

## 私有回传包登记

A报告：`a_formal_data_admission_review_return_2026-09-13_v1.zip`，32541bytes，18成员，SHA-256 `4641527e89c1b1f23b13a0a286893d7081c742fbc92b92cf06e88647e00b3d43`；Drive ID `14Nnf9iQBMET68F-BKFLd6YwZS7zc6Z90`，比赛数据目录。无敏感载荷，未修改共享权限。此处为回执登记，不等于本端下载校验。
