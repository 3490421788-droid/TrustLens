# INT-M2 远程同步记录（2026-09-12）

## 结论

2026-09-11 的 INT-M2 联合工作已发布到 GitHub 独立分支
`integration/INT-M2-UNIFIED`。首次远端闭合点经 `git ls-remote` 回读确认
为：

```text
0bd32ff0401d35493f89f66f01310e15c87f4da5
```

未创建 PR，未合并 `main`。远端 `main` 仍保持既有边界。

## 同步范围

- 对照点：`6e04b5da8c2cb6488791a7db431645611d3161d4`
- 昨日工作闭合点：`0bd32ff0401d35493f89f66f01310e15c87f4da5`
- 提交范围：`6e04b5d..0bd32ff`，共 42 个提交
- 内容变化：108 个受版本控制文件，10,542 行新增、140 行删除

主要交付包括：

1. 八模块同 Run 的真实 HTTP 联跑、运行来源台账与降级状态展示。
2. 正式评测真值合同、效果指标门禁、运行快照审计及四分钟 Demo 脚本。
3. PP-OCRv6 文件级模型锁和无启动依赖预检。
4. 1000 评论、八模块 20 次 HTTP、AIDE 前后图等压力与稳定性验证。
5. 390 图转码鲁棒性预览、AIDE/CO-SPY 矩阵和有损 WebP/JPEG 证据质量门禁。
6. 前端 Evidence 台账、模块运行状态、方法边界及桌面/390px 浏览器验收。

## 发布前验证

- Python：`553 passed`
- Ruff：全量通过
- mypy：本轮定向范围通过
- 前端：3 个测试文件、12 项测试通过；ESLint 和生产构建通过
- Demo 预检：`DEMO_PREFLIGHT_PASSED`
- OCR 锁：11 个文件，revision
  `paddleocr==3.7.0:lock=04a074321e53291ffb4e6a8e43823dbfc8c8527331390a2b25e3ee3972643147:files=11`
- 浏览器：桌面与 390px 窄屏无横向溢出，控制台 0 错误、0 警告

## 数据与公开边界

本次 Git 同步不包含模型权重、私有原图、评论原文、运行数据库、运行
Artifact 或 Image 2.5 生成结果。相关预览与真实运行产物继续位于 Git 忽略的
`artifacts/` 或本地记录中；正式准确率仍受独立 test 金标准和真实负类门禁阻塞。

## 远端复核命令

```powershell
git ls-remote --heads origin integration/INT-M2-UNIFIED
```

首次发布后回读结果与上述 `0bd32ff...` 完整 SHA 一致。本文及看板更新将在
后续文档提交中继续推送到同一分支，并再次回读远端 HEAD。
