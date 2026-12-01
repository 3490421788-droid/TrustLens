# INT-M2 方法页评测边界与运行档修正

## 结论

- 日期：2026-09-11（Asia/Shanghai）
- 分支：`integration/INT-M2-UNIFIED`
- 目的：避免演示页把真实运行错误显示为 `local_fixture`，并让正式评测阻塞在 UI 中可见。

## 修正内容

1. 方法页运行档不再硬编码，直接使用 `/health` 的 `profile`；后端未返回时显示 `checking` 或 `unavailable`，不推断运行状态。
2. 合同展示更新为 Case、Run、Evidence、Report、Manifest、GroundTruth 六类机器合同。
3. 正式数据明确显示为 `12 synthetic smoke`，说明其为单一正类且不能证明准确率。
4. 新增 `效果评测=blocked`，明确准确率、F1 与 Pixel IoU 尚未解锁。
5. “可以证明/不能证明”更新为当前八模块同 Run Evidence、Artifact 哈希和 weak polygon 边界；Image 2.5 数据明确保持隔离候选。

## 验证

- 前端测试：3 个测试文件、10 项测试全部通过。
- ESLint：通过。
- TypeScript + Vite 生产构建：通过。
- 实际 Chromium：1440×1100 与 390×844 两档检查，无横向溢出或文字裁切；控制台 0 错误、0 警告。
- 本地截图位于 Git 忽略目录 `output/playwright/`，只作为当前工作树视觉 QA，不进入提交。

## 边界

本次仅修正展示事实与评测边界，不把 HTTP 工程联跑提升为模型效果结论，也不改变任何运行时模型、融合规则或正式数据准入状态。
