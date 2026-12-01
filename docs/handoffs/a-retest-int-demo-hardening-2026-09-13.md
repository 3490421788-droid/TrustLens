# A 增量复验：INT-DEMO 回放内容与竞态门禁

- 日期：2026-09-13
- 远端分支：`integration/INT-M2-UNIFIED`
- 精确代码基线：`e82d81c0f658e0aa718c381c76c75c1e57d3114d`
- 前置复验包：`a_retest_queue_2026-09-13.zip`（代码基线 `7d36c7eb463ae5d27e45e484c5961d9db3752b4a`）
- 范围：仅 INT-DEMO 只读预跑入口的二次安全加固；B-VISION/B-REVIEW 继续按前置包复验

## 请 A 复验

1. Artifact API 返回的必须是最后一次大小、SHA-256 和内容检查通过的同一份字节，禁止校验路径后重新打开文件发送。
2. JSON Artifact 必须可解析且无敏感键、绝对路径或凭据形态；PNG/JPEG/WebP 必须实际解码、真实格式匹配且像素数不超过 4000 万；SVG 必须拒绝 DTD、Entity、脚本、`foreignObject`、事件属性和非片段外链。
3. Evidence 媒体类型与扩展名必须一致，交接目录内符号链接/重解析链接必须失败关闭。
4. 继续使用 A 已审核通过且无需重传的真实目录 `int_m2_a_handoff_run_2d366bd28a0a46658edb27521f28fc8c_2026-09-12/` 做实物预检与只读 UI 复验。

## 重跑命令

```powershell
git fetch origin
git switch --detach e82d81c0f658e0aa718c381c76c75c1e57d3114d

& '/path/to/anaconda/envs/trustlens/python.exe' -m pytest `
  tests/api/test_replays.py tests/api/test_openapi.py `
  tests/unit/demo/test_stack_launcher.py -q

& '/path/to/anaconda/envs/trustlens/python.exe' scripts/run_demo_stack.py `
  --preflight-only `
  --replay-root '<A 机已解压私有交接目录>'
```

## B 侧已验证

- 回放 API 专项：11 passed；负向覆盖最终读取后替换、损坏 JSON、Artifact 隐私、主动 SVG 和伪装 PNG。
- Python 全仓：612 passed、1 xfailed；唯一 xfail 是已延期的 P2 Markdown 门禁。
- Web：18 passed；ESLint、TypeScript/Vite production build 通过。
- A 已通过的真实 Run 目录继续预检通过：8 模块、8 Evidence、14 Artifact，snapshot SHA-256 `31c7f971096ea07272c4ee0f2712bd293e10f079d94cf03ca096cde75139dca5`。
- B 侧浏览器实看：1280×720 与 390×844 均无横向溢出；列表/报告页持续显示“预跑真实快照，不是现场推理”；报告含 14 个受控 Artifact 链接；控制台 0 error/0 warning。

## 边界

- B 侧双视口结果不替代 A 独立四分钟计时与视觉验收，任务继续保持 `REVIEW`。
- 不含真实 Run、Artifact、模型权重、原图、评论或凭据；这些私有材料不得进入 Git/Git LFS。
- 未校准分数不是造假概率，工程回放通过不等于正式检测效果通过。
- P2 Markdown 门禁与 B-STRESS 逐轮延迟/指纹明细不纳入本包。

## ZIP 上传回执

- 文件：`a_retest_int_demo_hardening_2026-09-13.zip`
- SHA-256：`e67e6078895cfbfe0b1e6230f112e34184e81d99590282eeea0c5a7eccf9ffad`
- 大小 / 成员数：13789 bytes / 8 个普通文件；ZIP 内 `MANIFEST_SHA256.txt` 全成员复算通过
- Google Drive“比赛数据”：文件 ID `11Jrbd5D_NFxmlZjLA9L3vC0aOUQ2f84N`
- Drive 回读：文件名、`application/zip`、13789 bytes、父目录 `[redacted]` 与上传 `success=true` 均一致
- 链接：<（私有分享链接已移除）>
- 共享权限：不修改
