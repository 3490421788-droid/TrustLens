# 真实评论结构化审核回传模板

## 目的与边界

在原 `comment_formal_review_2026-09-13_v1.zip` 的835条候选与9个商品组基础上，新增不含评论正文的结构化回传模板。它将商品用途决定、评论簇标签、账号行为依据、证据引用、双人角色和带时区审核时间变成机器门禁，但不预填真假、不修改生产阈值，也不因模板通过就声明样本规模或校准质量充分。

## 包内容

- `product_decisions.csv`：9行，填写 `admit_internal_calibration`、`retain_unlabeled` 或 `exclude`，以及依据、审核角色和带时区时间。
- `comment_clusters.csv`：已用9个 `indeterminate` 草稿覆盖全部835个 Comment ID；A可按证据拆分，但每个ID必须恰好出现一次。
- `README.md`：填写规则和严格边界。
- `receipt.json`：冻结原候选CSV的SHA-256、835行、9产品且不含评论正文。

`organic/coordinated` 必须同时有账号行为特征、标签依据和证据引用；创建角色不能等于独立审核角色。商品未批准进入内部校准时，其评论不得给确定标签。验证命令：

```powershell
python scripts/validate_comment_adjudication_return.py `
  --candidates /path/to/workspace/private_intake/comment_formal_review_2026-09-13_v1/comments_candidates_v1.csv `
  --product-decisions <A回传目录>/product_decisions.csv `
  --clusters <A回传目录>/comment_clusters.csv
```

## 上传回执

- 本地 ZIP：`/path/to/workspace/private_intake/comment_adjudication_template_2026-09-13_v1.zip`
- 大小：`3591` bytes；成员：`4`
- SHA-256：`2bf91afb81949a3cbc59d09e020f75ba4482d1d37a809fe633148033eab91645`
- Drive 文件 ID：`1A9X38VMP0GVal3OeBGP4Wx_3hEg6hZ54`
- 状态：上传成功；名称、MIME、大小和父目录回读一致
- 权限：沿用目录现有权限，未修改

本包是审核辅助包；原候选载荷仍以先前审核包为准，正式 Manifest 增量仍为0。
