# 9B 候选部署配置

本目录将此前只在工作区output和服务器发布目录里的必要配置整理为版本化模板，不包含机器凭据、SSH文件、代理订阅、模型权重、数据集或运行输出。既有 `services/api/config.py`、`configs/evidence_lora/` 固定合同和 `models/*.lock.json` 已跟踪，继续复用。

这些模板默认覆盖单图、正文、无评论的OCR/跨模态候选链路。双图可通过渲染器的两个显式 Face 参数配置；评论BGE环境、RAG和独立视觉模块仍须另外配置。不能依赖API类中的成员本机默认路径。

| 文件 | 用途 |
|---|---|
| `candidate.template.json` | 固定epoch1-r2、单次尝试、512 token的候选manifest |
| `settings.default.template.json` | 默认每进程1次分析 |
| `settings.demo5.template.json` | 显式演示每进程5次分析，使用单独会话输出目录 |

模板中的 `${DEPLOY_ROOT}` 表示已有API/OCR环境和SigLIP/OCR资产的根，`${CANDIDATE_RUNTIME_ROOT}` 表示已有冻结9B根，`${SESSION_ROOT}` 表示本轮输出根，`${CONFIG_ROOT}` 由渲染器绑定为配置输出目录。不会读取shell密码或个人配置，也不执行shell表达式。

为复现既有epoch1验收，冻结9B根仍须为 `/path/to/server/autodl-tmp/trustlens-9b-evidence`，保持model、prepared和adapter的原布局及哈希。变量只描述接收端位置，不授予更改冻结绝对路径合同或重新制作receipt的权限；另一个根只能用于隔离静态配置检查，不能据此声称真实复现已通过。

## 渲染和无卡检查

在包含这些文件的更新仓库根目录，使用已有API环境（Python3.11及Pydantic设置等依赖）：

```bash
API_PY=/path/to/server/autodl-tmp/trustlens-ui-acceptance-20261015-r1/env-api/bin/python
DEPLOY_ROOT=/path/to/server/autodl-tmp/trustlens-ui-acceptance-20261015-r1
CONFIG_ROOT=/path/to/server/autodl-tmp/trustlens-demo-config/session-01
SESSION_ROOT=/path/to/server/autodl-tmp/trustlens-demo-output/session-01

"$API_PY" -B scripts/configure_candidate_demo.py \
  --deployment-root "$DEPLOY_ROOT" \
  --candidate-runtime-root /path/to/server/autodl-tmp/trustlens-9b-evidence \
  --session-root "$SESSION_ROOT" --output-dir "$CONFIG_ROOT"
CUDA_VISIBLE_DEVICES=-1 "$API_PY" -B scripts/run_candidate_api.py \
  --settings "$CONFIG_ROOT/settings.default.json" --dry-run
CUDA_VISIBLE_DEVICES=-1 "$API_PY" -B scripts/run_candidate_api.py \
  --settings "$CONFIG_ROOT/settings.demo5.json" --dry-run
```

渲染器拒绝覆盖已有目标文件，不加载模型、不验证模型文件或安装依赖。dry-run只校验配置可加载及读取候选JSON，不能作为GPU、权重、依赖或完整模型身份验收。Windows本地可用绝对路径做隔离静态检查，不能用Windows输出路径替换既有实机冻结根。

未来具备GPU并获准真实演示时（本次配置整理未执行）：

```bash
"$API_PY" -B scripts/run_candidate_api.py \
  --settings "$CONFIG_ROOT/settings.demo5.json" --port 18086
```

使用 `settings.default.json` 保留1次保护。两份配置均保持失败计数、每次一次生成，范围及并发保护由API负责。单实例、单worker、不开reload。配置JSON显式传入的值优先于同名环境变量；不要期望用环境变量把显式default文件临时改成demo5。

前端仍按 `web/README.md` 启动，代理 `/api`、`/health`、`/dataset` 到回环18086。配置渲染和本地加载通过不代表此新增工具已部署或实机复验。此前无卡目录保存的运行版本为a55880bd，原始真实单图版本为67091229，分别见[演示记录](../../docs/demo/candidate-continuous-demo-20261015.md)。新工具首次真实启动应使用本提交完整源码，不能只把模板拷到旧源码旁就声称版本一致。

生成的配置含接收方路径，建议留在仓库外或被忽略的output目录；不提交机器专用.env、SQLite、上传材料或模型资产。

## 启用前后双图

双图在 OCR 后会执行人脸对齐，再把实际证据交给跨模态模块。单图可用并不代表双图环境已就绪。为避免沿用 Windows 本机默认路径，安装独立环境后，在新的配置输出目录渲染时同时传入：

```bash
"$API_PY" -m venv /absolute/path/to/env-face
/absolute/path/to/env-face/bin/python -m pip install -r requirements-face.txt
"$API_PY" -B scripts/configure_candidate_demo.py \
  --deployment-root "$DEPLOY_ROOT" \
  --candidate-runtime-root /path/to/server/autodl-tmp/trustlens-9b-evidence \
  --session-root "$SESSION_ROOT" --output-dir "$CONFIG_ROOT" \
  --face-python /absolute/path/to/env-face/bin/python \
  --face-task-model "$DEPLOY_ROOT/models/mediapipe-face-landmarker/face_landmarker.task"
```

这两个参数必须一起提供、均为绝对路径。渲染和 dry-run 不导入 MediaPipe、不读取模型，不等于实机检查通过。Task 文件应复用已有冻结资产，大小 3,758,596 bytes，SHA-256 为 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`；运行时会再次核验。发布完整源码时务必包含 `scripts/run_mediapipe_adapter.py`，不能只复制 OCR 和跨模态入口。

Linux 的 CPU 人脸运行库也需要 `libGLESv2.so.2`、`libEGL.so.1`。最小镜像若缺失，可将与系统 libglvnd 匹配的 Ubuntu 官方包核对哈希后解包到独立目录，用仅供 Face 的解释器包装器设置 `LD_LIBRARY_PATH`，再把包装器路径传给 `--face-python`；不要让它污染 OCR 或 9B 的动态库搜索路径。

前后图接受无需 EXIF 纠正的 RGB，以及 alpha 全为 255 的 RGBA PNG。后者只移除不参与显示的通道，RGB 像素和坐标不变，原文件不改写；证据保留原哈希，使用 v4 预处理标识并记录颜色转换。真正透明、灰度或需要 EXIF 旋转的输入仍会拒绝；原 RGB 路径保持 v3。

正式重试前，分别验证环境导入、Task 初始化、两张输入各能识别一张人脸。不要为了通过而跳过真实 Face 失败；`FACE_COUNT_UNSUPPORTED` 应提示用户改用分开的单人前后原图，保留 `partial_failed` 与下游跳过。几何诊断图也不等于独立鉴伪掩码。

重启前先检查原进程身份和是否有分析进行中，并保留日志。候选会话失败也计入次数；用尽后如需继续，应明确记录开启新会话，不能静默重置或无限重启。保留同一个数据、附件目录和数据库，才能继续访问既有上传材料与报告。
