# A 最终复验 INT-DEMO-01（2026-09-13）

- 最终被审基线：`integration/INT-M2-UNIFIED@90cb8086fc8cb5541b8f5fe3796790997c3d7e1c`
- 早期基线：`7d36c7eb463ae5d27e45e484c5961d9db3752b4a`
- 只读回放：`ebf49ff53ca8b4257bd3e159aad0532f25ca0a94`
- 安全加固：`e82d81c0f658e0aa718c381c76c75c1e57d3114d`
- 模块台账 UX：`e0f6b8d77e3aedd01fa05e44996f47eaa2748690`
- 结论：`PASS`，可从 `REVIEW` 更新为 `DONE`

## 三个复验包

| 文件 | 大小 | SHA-256 |
|---|---:|---|
| `a_retest_queue_2026-09-13.zip` | 12901 | `e9401ee53815079df1977f8d7e5bb9b1b1dda5815feae2da7bc01750a4baff3e` |
| `a_retest_int_demo_hardening_2026-09-13.zip` | 13789 | `e67e6078895cfbfe0b1e6230f112e34184e81d99590282eeea0c5a7eccf9ffad` |
| `a_retest_int_demo_replay_ledger_2026-09-13.zip` | 27740 | `f3cd2fa93521ec7927c94d634579ed2d26def2be78f3e66a3b2bfa6fb79268a9` |

三包的外层 SHA-256、大小、CRC32、路径安全和包内 Manifest 均由 A 独立复算闭合；包内不含真实 Artifact、原始私有内容或模型权重。

## 真实回放与安全门禁

- 私有 Run 包含 1 份 snapshot 和 14 个 Artifact；14/14 路径、大小和 SHA-256 一致，无重解析点。
- 快照为 completed，包含 8 个模块、8 条 Evidence、14 个 Artifact，业务 fallback 为 0，不含 fixture Evidence。
- 页面醒目标识“预跑真实快照，不是现场推理”，不复用 `local_fixture`。
- JSON、图像、SVG 内容解析，隐私检查，SVG 主动内容拦截，符号链接/重解析点拒绝和校验后替换竞态防护通过。
- Artifact 返回末次校验的同一字节，保留 URL 编码、`no-store`、`nosniff` 和 CSP 边界。
- 页面显示 8 行模块台账、8 条 Evidence、14 个受控 Artifact 链接、证据不足及“风险指数不是造假概率”。

## 验证结果

- D 盘短路径精确工作树 `git lfs fsck`：通过。
- Python 全仓：`612 passed, 1 xfailed`。
- Web：`18 passed`；ESLint、TypeScript 与 Vite production build 通过。
- 桌面视口：A 独立打开真实回放页，关键台账、口径和链接可见。
- 390px 视口：用户人工确认视觉正常，无长字段叠压或异常溢出。

C 盘深层 Codex 工作树首次出现的 11 个失败已排除：7 个为 Windows 长路径导致 claim marker 无法创建，4 个为该工作树 LFS 图片未物化。在 D 盘短路径、完整 LFS 的同一 `90cb808` 上全部消失，不记为 B 代码回归。

本轮没有把预跑快照写成现场实时推理，也没有把 synthetic smoke 写成准确率或真实域泛化结论。未创建 PR，未合并 `main`。
