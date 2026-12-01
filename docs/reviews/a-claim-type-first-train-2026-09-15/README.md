# A 独立复核：首训宣称类型合同与 60 条文本草稿（2026-09-15）

## 总体结论

`CHANGES_REQUESTED`，当前不得启动训练。

A 对精确提交 `integration/INT-M2-UNIFIED@ca2a13a9d930649efa7937d580f82444f01deeca` 及冻结草稿字节完成独立复核，不以 `main` 或分支更新时间代表项目进度。草稿生成和禁用门禁正确，60 条文本的当前标签提案质量可用；阻塞项集中在标签枚举冻结、跨 split 模板泄漏、独立 test 隔离和来源许可证据。三个裁决如下。

## 1. 类型定义与逐条标签裁决

`PASS_WITH_NOTES`，仅表示当前草稿内容审核通过，不等于形成可训练的批准文件。

- 文件：`claim_type_first_train_60_draft_2026-09-14_v2.jsonl`。
- A 实测：38,001 bytes，SHA-256 `7fd5cb3e7e7963a8d228da09ab88d4bbf4ecd749e3e4a837b09351981ea5c466`；UTF-8 无 BOM、纯 LF、60 行。
- A 用被审生成器独立重建后与下载文件逐字节一致。
- 60/60 `text_sha256`、整句 Python Unicode `[start,end)` 跨度、字段集合和唯一 ID 通过。
- 五类提案逐句检查未发现错标：`efficacy=10`、`absolute=10`、`time_promise=10`、`medical=17`、`endorsement=10`；其中 7 条为 `medical + endorsement` 合理重叠，10 条为全零对照。
- 全零只表示五类均未出现；所有记录继续没有真假、功效真实性或安全性标签。

必须先关闭一个合同冲突：本轮使用 `time_promise`，而现行技术路线的 Claim 示例仍写 `time_bound`。B 需选择唯一规范枚举并同步路线、配置、生成器、校验器和未来 runner；若改名，所有受影响记录与外层 SHA 必须生成新版本，不能沿用本裁决的字节绑定。

当前文件仍是草稿：`approved_labels=null`、`review_status=draft`、`split_frozen=false`、`license_review_status=pending_independent_review`、`training_authorized=false`。A 的内容检查不能把这些字段自动改成批准状态；须由 B 生成新的不可覆盖版本并重新提交精确 SHA。

## 2. 分组与切分裁决

`CHANGES_REQUESTED`。

36/12/12 的计数正确，10 个 `group_id` 各自没有横跨 split；但该分组不足以阻断模板泄漏：

- 10 个 recipe 组都按完全相同的六槽位顺序组织：`efficacy / absolute / time / medical / endorsement / zero`。样本 ID 后缀与标签槽位一一对应。
- train、validation、test 中存在明显的同标签近似句式；A 的字符序列相似度抽查最高为 0.667，时间承诺、治疗、背书和功效模板均跨 split 复用。
- proposed test 的正文和标签不仅与 train/validation 位于同一 JSONL，还完整写在 B 提交的生成器中；训练开发者已经可见，不能称为独立 test 或盲测集。
- 当前 validation 也只能用于训练管线机械冒烟，不能用于可信阈值选择、模型优劣或泛化判断。

最短整改路径：

1. 将当前 60 条明确降级为 `development_pipeline_smoke`，只允许 train/development-validation，不设置或宣传独立 test 指标；或补充能覆盖真实生成模板来源的 `template_family_id`，按模板族整体切分并增加足够多样文本。
2. 另建不进入 B 生成器、训练文件或开发日志的独立 test；由非训练开发者保管批准标签，训练结束和阈值冻结后才评测。
3. test 不选阈值、不调参；若 B 已查看标签，该批只能作为开发集，不能重新命名为盲测。

## 3. `supervised_claim_type_training_smoke` 用途裁决

`NOT_AUTHORIZED`。

本裁决明确绑定当前 38,001-byte 草稿 SHA；该字节自身声明 `training_authorized=false`，且切分未通过、标签枚举未冻结、来源许可仍 pending，因此不能作为监督训练输入。人脸 `internal_unlabeled_preparation` 批准与本任务无关，禁止借用。

来源声明为新撰、全合成、B 辅助创作，逐句未发现明显第三方正文；但现有记录没有冻结具体生成工具/模型、适用条款或人工改写责任，也没有可审计的 `license_or_permission` 与允许用途范围。B 需在新版本中补齐生成来源、人工责任、许可依据、允许的内部训练/比赛展示范围及公开再分发边界。

即使数据整改通过，以下工程前置仍须独立关闭后才能真正开训：MacBERT 精确 revision、模型资产 SHA、代码/权重/底座与训练数据许可，训练 runner、UTF-8 日志、失败原子性、断点恢复，以及只用获批训练样本的两条输入冒烟。`training_enabled` 在这些条件全部闭合前必须保持 `false`。

## 实现与自动化检查

被审生成器只创建未批准草稿，拒绝把输出写入 Git，且使用 `xb` 防止覆盖；训练配置中的模型、数据、标签、切分和用途审核 SHA 均为空，`training_enabled=false`、`formal_metrics_enabled=false`。本提交没有训练 runner、模型权重、checkpoint 或指标产物，也没有改人脸批准范围。

| 验证 | A 本机结果 |
| --- | --- |
| 草稿专项 | `2 passed in 0.08s`，退出码 0 |
| A 独立文件/字段/标签统计 | 60/60 通过，切分泄漏结论见上 |
| Python 全仓 | `893 passed, 1 xfailed in 102.50s`，退出码 0 |
| Ruff check | `All checks passed`，退出码 0 |
| Ruff format --check | `2 files already formatted`，退出码 0 |
| 库存总账校验 | 退出码 0 |
| `git diff --check dcd4cf5..ca2a13a` | 退出码 0 |
| `git lfs fsck ca2a13a` | `Git LFS fsck OK`，退出码 0 |

本报告只进入 A 审核分支，不替 B 修改产品代码或重写草稿；下载 JSONL、模型、缓存和运行产物不进入 Git/Git LFS。不创建 PR，不合并或推送 `main`，不启动训练。
