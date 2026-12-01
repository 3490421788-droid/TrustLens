# 9B 候选连续演示与真实单图验收记录

## 已有真实验收

2026-10-15 在提交 `67091229a635ecf2ece54a6b20b44695696809cb` 上，由 Windows Chrome 新单图表单上传一份固定原图及正文，实际运行 PP-OCRv6 → SigLIP 2 / Qwen3.5-9B epoch1 LoRA，读取报告、四项真实证据附件，并从本浏览器报告档案复看。Face 为 `skipped/FACE_PAIR_NOT_APPLICABLE`，无重试、无 fallback，模型生成 121 token 并正常 EOS；总体结论保留 `insufficient`。

Run 为 `run_94687c72115d4fbab0cae58e49a011f1`。**43.425 秒是这一次单样本完整分析的耗时**，其中 OCR 4.506 秒、跨模态 38.909 秒；包括启动、校验及模型处理，不是单独的 token 解码耗时。只有一份工程回归输入，不能据此给出整体延迟、吞吐、准确率或泛化结论。

私有包 `trustlens-new-ui-6000d-acceptance-20261015-r1.zip` 已上传“比赛数据”目录：

- Google Drive 下载（私有分享链接已移除），文件 ID `1aHT1jfmyWvLhk7hU_zflioOFjnp3okNr`。
- 大小 15,171,746 字节，SHA-256 `6c104221c2b04f0a38dc2b109807e1b29cf6b40db23f80cb7dead43aa79b9694`；上传后已回读名称、大小与目标目录，未调整共享权限。
- 包内 `browser/new-ui-single-real.webm` 为未剪辑的真实操作录像；`browser/` 另含 5 张截图、网络记录与报告快照。录像不是精修赛事成片。
- 包内 `http/` 保存原始 Case/Run/Report/Evidence、模型 token/JSON、OCR 可视化和附件哈希收据；`server-evidence/` 保存原始 API/GPU/依赖日志、freeze、设置、候选配置、SQLite 和固定提交源包。逐项大小和 SHA-256 在包内 `files.sha256.json`。
- 原始成功 adapter 子进程 stdout/stderr 没有被当时 runner 持久化；不能把后续补跑日志当作该次原始日志。

本机工作区记录位于 `output/new-ui-single-image-acceptance-20261015-r1/6000d-connection/`，录像位于 `output/playwright/trustlens-6000d-20261015/`。这些真实运行材料不进入 Git/Git LFS。

## 连续演示的有限预算

部署manifest、默认1次/演示5次settings模板及安全渲染/启动命令现已独立纳入版本控制，见[部署配置](../../configs/deployment/README.md)。此前服务器使用的机器路径JSON不直接复制进Git。

此前预算写死为每个 runner 一次分析。当前增加 API 设置 `xmodal_candidate_analysis_limit`，环境变量为 `TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT`：默认 **1**，可显式设置 **1–10**，连续演示建议 **5**。

预算仅约束显式启用的 9B 候选。每个获准分析即消耗一格，OCR、输入或后续执行失败也不退回；耗尽返回 HTTP 503 / `CANDIDATE_REQUEST_BUDGET_EXHAUSTED`。候选分析正在运行时，新请求返回 HTTP 503 / `CANDIDATE_ANALYSIS_IN_PROGRESS`，不启动第二条模型链，也不占下一格。等待当前请求结束后再手动提交。

每次分析的候选 `max_attempts=1`、`max_new_tokens=512`、BF16/单卡、固定提示/输入身份、180 秒上限及原始失败记录保持。候选 manifest 中的 `max_attempts` 是**每次生成尝试数**，不要将它改成会话分析次数。默认 4B 路由不受此设置约束。

预算在进程内，因此演示用 **一个 API 实例、一个 worker、不开 reload**。重启或多个实例会分别创建预算；这是有限连续演示配置，未实现跨实例的总额度控制，也不是多用户吞吐方案。

## 下一次启动命令

以下命令供下一次获准的演示会话使用。本次收尾没有执行它们，没有连接服务器或新增 GPU 生成。先在 `<UPDATED_REPOSITORY>` 放置包含本记录与预算配置的更新源码；私有包内的旧 `6709122` 源码仅复现当时一次验收，**不支持新的预算环境变量**。不要直接把旧 `serve.py` 指向旧源码后声称连续配置生效。

在保留了此前环境与资产的 Linux 目标上，使用已更新的仓库目录和新的会话输出目录：

```bash
cd "<UPDATED_REPOSITORY>"
export DEMO_ROOT=/path/to/server/autodl-tmp/trustlens-ui-acceptance-20261015-r1
export DEMO_SESSION="$DEMO_ROOT/demo-session-01"
mkdir -p "$DEMO_SESSION"

export TRUSTLENS_RUNTIME_PROFILE=local_fallback
export TRUSTLENS_DATABASE_URL="sqlite+aiosqlite:///$DEMO_SESSION/trustlens.db"
export TRUSTLENS_DATA_ROOT="$DEMO_SESSION/cases"
export TRUSTLENS_ARTIFACT_ROOT="$DEMO_SESSION"
export TRUSTLENS_OCR_PYTHON="$DEMO_ROOT/env-ocr/bin/python"
export TRUSTLENS_OCR_DETECTION_MODEL_DIR="$DEMO_ROOT/models/ocr/PP-OCRv6_medium_det"
export TRUSTLENS_OCR_RECOGNITION_MODEL_DIR="$DEMO_ROOT/models/ocr/PP-OCRv6_medium_rec"
export TRUSTLENS_XMODAL_ENABLED=true
export TRUSTLENS_XMODAL_PYTHON=/path/to/server/autodl-tmp/trustlens-9b-evidence/env/bin/python
export TRUSTLENS_XMODAL_SIGLIP_MODEL="$DEMO_ROOT/models/siglip2-so400m-patch14-384"
export TRUSTLENS_XMODAL_CANDIDATE_MANIFEST="$DEMO_ROOT/candidate.json"
export TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT=5
export TRUSTLENS_REAL_ANALYSIS_TIMEOUT_SECONDS=180
export TRUSTLENS_RAG_ENABLED=false
export TRUSTLENS_IML_VIT_ENABLED=false
export TRUSTLENS_CO_SPY_ENABLED=false
export TRUSTLENS_AIDE_ENABLED=false
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK=True
export PADDLE_PDX_CACHE_HOME="$DEMO_SESSION/paddlex-cache"

"$DEMO_ROOT/env-api/bin/python" -c \
  'from services.api.config import ApiSettings; s=ApiSettings(); print(s.xmodal_candidate_analysis_limit); assert s.xmodal_candidate_analysis_limit == 5'
"$DEMO_ROOT/env-api/bin/python" -m uvicorn services.api.app:app \
  --host 127.0.0.1 --port 18086 --workers 1
```

`candidate.json` 仍将冻结模型根指向 `/path/to/server/autodl-tmp/trustlens-9b-evidence`，布局为 `model/`、`prepared/approved83-dev4-schema-r2-20261013/`、`runs/approved83-dev4-epoch1-20261013-r1/adapter/`。只更换代码与本次输出位置，不能为跨机运行改动被冻结的绝对路径身份合同或伪造 receipt。Python/依赖版本及首次安装原始命令在上述私有包中；环境目录未保留时需按清单恢复，不能仅凭文件路径认为依赖存在。

本地连接使用用户下一次确认仍有效的 SSH 主机/端口及已核验公钥，将本机回环 18086 转发到服务端回环 18086。前端按 `web/README.md` 启动，并确保 `/api`、`/health`、`/dataset` 代理到 `http://127.0.0.1:18086`。按单图入口逐次提交；每次请求等待完成后再提交下一份。超出本会话额度时，由操作人核对已有次数和失败原因，再明确开始新会话；页面不会自动重启服务或重新生成。

结束 API 用 Ctrl+C，核对本任务进程与 GPU 占用后保存报告/证据；是否关闭服务器由用户决定。历史报告复看只读取既有产物，无需重新生成。

## 本地验证与尚待事项

2026-10-15 本地 CPU 定向验证 22 项通过：默认额度、环境变量 5、非法额度拒绝、连续两次 HTTP 分析与各自报告、成功/降级/上游失败计数、并发拒绝不消耗下一格、非候选路径不受限。未加载真实模型、未启动监听服务，不能将这些合成测试称为新增服务器实测。Ruff 定向检查通过。此次有限预算更新尚未部署到 GPU 服务器；下一次演示时应部署更新源码，保留旧实测版本和证据。

本轮已完成的真实单图验收与录像无需重跑。剩余交付工作包括正式演示视频剪辑，以及按赛事最终材料清单准备/复核 PPT、设计文档、数据包和源码运行 ZIP；这些不由一次单图验收自动宣布完成。首页候选接入待完成静态文案可另行同步；报告档案当前是本浏览器最近记录，当前页面没有整份报告导出按钮。

## 同日续记：无卡同步与本地交付入口

用户恢复无卡模式后，已将运行提交 `a55880bd1445466069f73ce78753fae2033dab18` 的110个文件同步到独立目录 `/path/to/server/autodl-tmp/trustlens-release-a55880bd-20261015-r1`，逐项大小及SHA-256通过。原验收目录、配置和冻结模型根保持原字节。当前未发现GPU设备节点，未加载模型、启动监听服务或更改租赁模式。

独立目录包含 `launch_api.py`、`settings.default.json` 和 `settings.demo5.json`。无卡环境中只执行了以下配置验证，分别返回分析预算1和5、生成尝试数1：

```bash
API_PY=/path/to/server/autodl-tmp/trustlens-ui-acceptance-20261015-r1/env-api/bin/python
RELEASE=/path/to/server/autodl-tmp/trustlens-release-a55880bd-20261015-r1
CUDA_VISIBLE_DEVICES=-1 "$API_PY" -B "$RELEASE/launch_api.py" --settings settings.default.json --dry-run
CUDA_VISIBLE_DEVICES=-1 "$API_PY" -B "$RELEASE/launch_api.py" --settings settings.demo5.json --dry-run
```

后续具备GPU且获准实际推理时，导出上文离线环境变量，再执行 `"$API_PY" -B "$RELEASE/launch_api.py" --settings settings.demo5.json --port 18086`。省略settings参数使用默认预算1。本轮没有执行该启动命令，无卡配置通过不等于新增GPU验收。

本地统一入口为工作区 `output/delivery-finalization-20261015-r1/index.html`，汇总真实录像、混合来源测试ZIP、验收结果、代码分支、实际启动路径、官方材料对照和PPT结果页补充文案/图表CSV。原PPT及大文件不复制覆盖。

真实录像保留原WebM，并经本地CPU转换为H.264/yuv420p MP4，437.16秒、1440×1000/25fps、原速未剪辑、无音轨。MP4为4,856,033字节，SHA-256 `1875f0b4ee9508ba05f74c9d89def9e63be51f2bb99febf3b585742a0f889368`，已上传“比赛数据”并回读名称/大小：MP4下载（私有分享链接已移除）。未调整共享权限。

测试ZIP仍复用 `TrustLens_测试数据_待提交暂存_20261015.zip`，60,025,760字节、351成员，SHA-256 `a3404673a9a7937862e16af45845fa464bc8a0fee64b724bb4b5a56d433d3cf8`，本轮哈希与CRC通过。其62来源Case/63视图/92输入图为混合来源，不能整体冠以“自制”；输入与答案/来源说明分开，最终自制或加工子集说明仍需选定。

本轮只读取既有官方页面归档，保留PPT封面、末页和模板验收记录，未确认最新PPT前不改文件。最终视频剪辑、最新PPT选择及正文更新、测试提交子集与登录入口的文件规格/截止/最新条款仍待处理。未正式提交比赛。
