# 成员 B 2026-08-06 工作日志

> 记录时间：2026-08-06 16:34（Asia/Shanghai）
> 当前分支：`b/B-FACE-01`
> 当前提交：`61adf1f9bc58deb051d1e5b8cdac6d6903422f8d`
> 结论：MediaPipe、IML-ViT、CO-SPY、AIDE 的本地正式 Evidence 1.1 Adapter 与 B-EXP 本地运行合同均已实现并推送；A 第三轮确认 FACE 上一轮三个问题均已关闭，但新增发现 Evidence 校验晚于正式 Artifact 发布的 P1 事务缺口，继续保持 `CHANGES_REQUESTED`。服务器、第二台电脑 LFS 和集成分支仍未完成。

## 1. 今日分支与远端状态

| 分支 | 远端 HEAD | 今日结果 | 全仓测试 |
|---|---|---|---:|
| `b/B-FACE-01` | `61adf1f` | A 已确认上一轮三个问题关闭；新增 Evidence 预校验顺序 P1，待 B 修复 | 221 passed |
| `b/B-VISION-01` | `1010f26` | IML-ViT 正式 Evidence 1.1 Adapter、真实权重复跑及共享完整性修复 | 229 passed |
| `b/B-AIGC-01` | `97bbe0d` | CO-SPY 与 AIDE 两路正式 Evidence 1.1 Adapter、真实权重复跑及共享完整性修复 | 240 passed |
| `b/B-EXP-01` | `2f8c048` | 严格实验配置、成功/失败 manifest、断点恢复、系统指标和独立哈希复核 | 248 passed |

`main` 保持 `444f4ac`，今日没有创建 PR、集成分支或合并 `main`。

## 2. Adapter 与 Evidence 完整性

### MediaPipe FACE

- 第一轮完整性整改：`ff3dc50`；第一轮交接：`f4e4597`。
- A 第二轮报告：`14a7f43`；第三轮报告：`e0eb51e`，结论仍为 `CHANGES_REQUESTED`。
- 第二轮代码修复：`29dd976`；复验交接：`3618904`；双 Artifact 时间窗测试：`61adf1f`。
- Evidence Artifact SHA-256 现在直接由发布前不可变内存 payload 计算；正式文件只与已登记期望值比较，不会为被改写内容重新签名。
- 发布后到 Evidence 返回前改写 `alignment.png` 或 `raw_output.json` 均返回 `DATA_INTEGRITY`。
- 正式 Artifact 读取 `OSError` 转换为 `DATA_INTEGRITY`；PNG `tobytes()` 异常转换为 `ARTIFACT_WRITE_FAILED`。
- A 原专项范围在 B 环境为 `97 passed`；全仓 `221 passed`，Ruff/Mypy 通过。
- A 第三轮独立复验确认以上三个边界全部关闭，但发现新的 P1：当前调用顺序仍是先发布正式 Artifact，再执行 `Evidence.model_validate()` 和 `validate_evidence_context()`。非法后端字段会留下正式目录，并让同一 Evidence ID 的重试被 `ARTIFACT_EXISTS` 阻断。
- 下一修复必须先用确定相对路径和内存期望哈希构造/校验 Evidence，通过后才调用 `write_artifact_set()`；失败不得发布目录，下一次调用必须可重试。

### IML-ViT

- 正式 Adapter 基线：`cf2bb37`；同步第一轮事务修复：`1fa80a7`；最新共享修复后 HEAD：`1010f26`。
- 输出 mask 与 raw JSON 两个 Artifact，记录真实 pad/normalize/crop 链，不虚构 resize。
- `case_smoke_001/img_after` 两次真实运行一致：
  - mask SHA-256：`f0d63325a99034a6c8f8b84d96af2c1e5fd82cd25398b85fcea122f32faacf96`
  - raw JSON SHA-256：`3e2cc41ab96aa99cd342f59b2616e927aeac7f1ec3d76a43309f8682e985571c`

### CO-SPY 与 AIDE

- CO-SPY 正式 Adapter：`7112f6c`；AIDE 正式 Adapter：`52c0b53`；AIGC 审阅交接：`5b74dfc`；共享修复后 HEAD：`97bbe0d`。
- 两路均复核 CaseImage、源码 commit 和权重 SHA-256，并通过 stdin 消费同一份已校验图片字节。
- sigmoid/softmax 只记为未校准排序分，不描述为 AIGC 概率。
- CO-SPY 两次 raw JSON SHA-256：`5decb47607de7591b211f0cfa4ba12d102e9ece936186611b77665932bd1e2ec`。
- AIDE 两次 raw JSON SHA-256：`613d7e30df5164517a44b7b8a4f1e4fa3d8411e07962e046c8c8a735ae97ce86`；Evidence SHA-256：`9136900347c610afb64d18cd6b963338ad3c780b7e54cf8df4d6e025a468677a`。
- AIDE 本机推理 `677.5430 ms`，峰值显存 `3632.059 MiB`；这些是单机资源记录，不是服务器 P95。

## 3. B-EXP 本地实验合同

- 实现提交：`0907646`；独立 verifier 与文档：`3080ce2`；共享完整性修复后 HEAD：`2f8c048`。
- 启动前强制复核 Git commit、干净工作树和 DatasetManifest SHA-256。
- 成功和失败均写 `run_manifest.json`；失败另写稳定 `FAILURE.json`。
- 显式 `--resume` 会归档旧失败、追加日志并传入最新 checkpoint，不覆盖历史。
- 独立 verifier 重算配置和所有 Artifact 的大小/SHA-256，并拒绝额外文件、缺失文件、符号链接、路径逃逸及状态不一致。

本地合同记录：

| run ID | 结果 | manifest SHA-256 |
|---|---|---|
| `20260806-2000-b-B-EXP-01-success` | 1 attempt，12 samples，6 artifacts，completed | `ee0e11403a5f241bcc4d840857444ffe68dbbc26bf9a32be5950f908b9803233` |
| `20260806-2001-b-B-EXP-01-resume` | 首次 exit 7，第二次从 checkpoint 恢复；2 attempts，9 artifacts，completed | `06cbdb53037cfee978eb5e6045e0eaab7e5cfd3edc3a32e149f7628fa093889d` |

原始配置、日志、系统指标和 run 目录位于 Git 忽略的 `artifacts/`，未提交仓库。

## 4. 数据、环境与质量门禁

| 项目 | 今日状态 |
|---|---|
| B 正式解释器 | `/path/to/anaconda/envs/trustlens/python.exe`，Python 3.11.15 / Pydantic 2.13.4 |
| 数据合同 | 12 Case、24 图片、12 掩码完整校验通过，0 错误、0 警告 |
| JSON Schema | 使用锁定 Pydantic 2.13.4 重导出无差异 |
| 模型/权重 | 保持 `/path/to/trustlens` 仓库外，不提交 Git/LFS |
| 本地 Artifact | 保持 `artifacts/` 忽略，仅在日志登记 SHA-256 |
| 系统 Python 3.13 | Pydantic 2.10.3 会产生 Schema 差异，不用于项目验收 |

## 5. 协作结论与未完成边界

1. `5b74dfc` 属于 B-AIGC 交接，不属于 B-FACE；提交归属已在第二轮交接中更正。
2. AIGC review 的消息经用户确认是误会，没有新的远端 AIGC 审阅问题。
3. FACE 继续保持 `CHANGES_REQUESTED/REVIEW`；A 已复验 `61adf1f` 并在 `e0eb51e` 登记新的 Evidence 预校验顺序 P1，通过前不建立集成分支。
4. A 第二台电脑报告中的 PNG 指针问题属于 `GATE-LFS`，需执行 Git LFS 拉取与跨机哈希复核。
5. `B-SERVER-01` 仍无账号、共享盘和真实 GPU 配置；tmux、flock、SSH 断线保持、服务器 P95 和显存门槛均未验收。
6. `B-DATA-60` 尚未开始正式扩量；现有 12 Case 仍是合同冒烟集，弱掩码不是 Pixel-IoU/Pixel-F1 金标准。
7. 用户已取消自动关机指令，任务结束不得自动关机。

## 6. 下一步顺序

1. 在 `b/B-FACE-01` 修复 `e0eb51e` 的 Evidence 预校验顺序 P1，增加非法字段不发布且可重试测试，再请 A 第四次复验。
2. A 独立复核 12 张弱标注，另一台电脑完成 LFS 拉取和 Manifest 哈希对照。
3. 无服务器权限期间继续推进 `B-DATA-60` 的数据扩展框架与合规素材制作。
4. 获得服务器权限后补做 `B-SERVER-01`，再用 B-EXP 入口验证 tmux、flock、GPU 锁和服务器标准档。
