# SigLIP 正文长度边界修复（2026-10-18）

## 问题与实际原因

真实单图入口上传成功后，分析返回 `model runner exited with code 1`。当前接口没有持久化子进程 stderr，所以这一提示本身无法定位具体模块。

在本轮独立诊断目录，以用户已上传的同一 Case 单独运行 OCR 成功；原文为 151 字符，SigLIP 分词后 114 token，而冻结 SigLIP 文本塔的 `max_position_embeddings` 为 64。原实现使用 `padding=True` 且没有启用截取，真实 GPU 探针在 `get_text_features` 复现：

```text
Sequence length must be less than max_position_embeddings
(got sequence length: 114 and max_position_embeddings: 64)
```

该错误发生在 Qwen reviewer 前，不是模型给出的真实性判断。上传材料没有损坏，不需要通过缩短这份合法正文来规避后端问题。

## 修改

- `SiglipSimilarityBackend` 从实际模型配置读取文本容量，显式限制粗筛编码长度；短文本继续使用原 padding 方式，避免无关的短文本分数变化。
- 记录原始/编码 token 数、模型容量、截取方向和是否截取。粗筛范围记录在 `cross_modal_raw.json`，超过上限时同时写入 Evidence 和 summary 的适用边界。
- 真实 backend 的预处理和未校准分数版本升级为 v2；未改变 Qwen 的完整原文、冻结 prompt、epoch1 LoRA、解码合同、单次生成预算、判断合同或输入图片。
- 不更改默认 4B/显式 9B 的路由，不通过降级为 fixture 掩盖故障。

## 验证

- 离线微型真实 SigLIP 回归覆盖短文本、64 token 边界及 114 token 长文本。只构造随机小模型，不下载权重、不使用生产 9B；相关 adapter/runner 测试共 **55 passed**。
- 另测粗筛截取记录、完整原文仍交给 reviewer 与证据引用；API 回归 **23 passed**。
- 初次在受限本机进程中运行到 API 组时停滞，停止该测试进程后，在正常权限进程中完成上述定向组。第一次结果不作为全组通过证据。
- Ruff 和 `git diff --check` 通过。
- 全量 Mypy 检查 70 个源文件，仍报告本机缺失可选 `mediapipe` 的 3 条 import-not-found；本轮未安装依赖，不将全量类型检查记作通过。

服务器用当前用户 Case 的真实 SigLIP 权重再跑同一探针通过，记录 `original_token_count=114`、`encoded_token_count=64`、`text_truncated=true`，得到有限相似度。相似度不是风险概率，不能据此认定图片真假或功效。

## 本轮部署和后续操作

在 `main@c8fa789c1149f22dde46a2aea8c5eac1abb2dc63` 的本轮发布目录中，仅备份并原子替换 `src/adapters/xmodal.py`，API PID 保持 2313，没有重启 API 或重置分析额度。服务器当前运行状态应描述为该基线加本次源文件修复，不能继续声称所有文件与基线提交完全一致。

- 替换前 SHA-256：`b8df92b0f96b1c643cf000d72e61bb58b2954c92de52defa5bf7e9ad72f4371ab`。
- 替换后 SHA-256：`d3926d1eefcfc066e75d3b81f4c2697407c830d873bce9ac2667a8c69bef0f0a`。
- 原始文件、异常 traceback、修复回执和探针输出保存在服务器本轮 `diagnostics-01/`，旧验收、权重和训练产物保持原字节。

诊断只单独执行 OCR 与 SigLIP，没有再次提交 API 分析或调用 Qwen 生成。用户可在保留上传状态的原页面重新提交，不必重新上传。**完整 9B 报告仍需由该次重试的实际 Run / Evidence 验收**；这份记录不宣称新的端到端通过、准确率、泛化或掩码/热力图验证，也没有向远端 Git 仓库提交这些改动。

## 同日用户重试的实际结果

用户随后在原页面重试，产生 `run_0388a66484dc4c51bc62cafc26b66055`，状态 completed，耗时 62,435 ms。实际 OCR 与 cross_modal 证据均可读取，跨模态生产者为 `SigLIP 2 + Qwen3.5-9B + epoch1 LoRA (candidate)`；单图 Face 正常跳过，无 fallback。该条报告仍保留证据不足，不能外推为模型准确率或双图链路已验收。后续本次提交将长度修复与面向用户的报告阅读层一并版本化。
