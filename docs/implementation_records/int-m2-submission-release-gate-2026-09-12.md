# INT-M2 提交包发布门禁（2026-09-12）

## 问题与结论

审查发现旧提交包构建器只校验 `license_or_permission` 非空，因此
`pending_final_terms_review` 也可能进入正式 ZIP。该边界已改为失败关闭；当前
12 例 smoke 仍可用于内部合同联调，但在许可最终复核前不能被误打成正式提交包。

## 新增门禁

- 默认许可只接受 `team_owned`、`team_authorized`；额外值必须在本次构建命令中
  通过 `--approved-license` 精确列出。
- 拒绝 `file://`、Windows 绝对路径和 `private_intake` 来源引用。
- 拒绝正文或评论中的明显邮箱、中国大陆手机号和身份证号形态；错误只报告 Case
  与字段位置，不回显原文。
- Case 在复制到临时区的同一读取点执行政策校验，避免校验后替换输入内容。
- 源图哈希通过后必须用共享发布图片检查器完整 verify，复制后再次检查；损坏图片
  即使哈希已登记也不能进入 ZIP，单图上限 4000 万像素。
- 只接受内容与扩展名一致的静态 JPEG、PNG、WebP；拒绝格式伪装、动画图及作者、
  GPS、相机序列号等敏感或不可读取的 EXIF。
- 目录和 ZIP 均在临时区生成；暂存 ZIP 与最终 ZIP 各执行一次清单、大小、SHA-256、
  图片原哈希和安全路径验证。任一步失败均不发布候选目录或 ZIP。
- 目标已存在时继续拒绝覆盖。

## 验证

- `tests/test_build_submission_package.py`：`13 passed`
- Ruff：变更文件通过
- mypy：2 个变更文件通过
- 构建器、独立审计器与共享图片检查器合并定向：`24 passed`
- 项目标准 Python 3.11.15 最终全量回归：`576 passed`
- 全仓 Ruff：通过；本轮关键文件 mypy：通过
- 当前 smoke Manifest 实跑：返回
  `RELEASE_PERMISSION_NOT_APPROVED: case_smoke_001 permission is not approved`
- 失败后输出目录：不存在
- 失败后 ZIP：不存在

原许可与事务发布门禁闭合点为 `bbb2daac025491d1174c3eb3aeeb3108e2b0a7eb`；
共享图片安全检查增量为 `2c27ab446ebe1cada88374a9c44c2340711ce800`。

## 保留边界

正则门禁只能识别明显个人信息形态，不能代替逐样本人工隐私与许可审核。额外许可
值必须有独立审核凭证，不能为了通过构建而随意加入命令。
