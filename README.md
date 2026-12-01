# TrustLens 妆鉴

TrustLens is an open-source reference implementation of a multimodal evidence agent for beauty content. It connects visual, claim, review and image–text checks to a report with traceable evidence.

[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB.svg)
![React 19 + Vite](https://img.shields.io/badge/React_19%20%2B%20Vite-646CFF.svg)

妆鉴源自天池 532496「信任守护师—创造者的 AI 卫士」赛题。它把种草帖正文、图片和可选评论放进同一条分析流程，输出判断、风险提示、证据与下一步核查建议。可运行的参考架构涵盖材料提交、模块调度、证据报告和档案回查。[赛题与验收背景](competition_requirements/赛事要求与验收清单.md)

## 四维取证

| 取证方向 | 可回查的依据 |
| --- | --- |
| 视觉篡改与 AIGC | OCR 文字和位置、前后图对齐与差异、局部掩码和全图生成异常信号，取决于运行档和启用的模块 |
| 功效宣称 RAG | 宣称原句、监管或公开资料片段、证据适用范围与功效证据缺口 |
| 评论异常 | 重复片段、时间聚集等异常模式，带原文及可用时间字段 |
| 图文一致性 | 图片、OCR 文字和帖子正文的对应或冲突，保留关系不确定与证据不足状态 |

Evidence 记录关联原始材料、模块身份、发现和附件。Report 汇总证据、判断、风险、局限和建议，并呈现可回查的发现与下一步行动。

## 架构与界面

从浏览器提交材料，FastAPI 校验输入并调度已配置的模块。报告汇总各模块的发现，并将文字定位、图片附件与评论线索关联回原始材料。[架构与数据流](docs/showcase/README.md)

## 开源模型栈与数据

| 环节 | 工程基线与候选 |
| --- | --- |
| 编排、图文推理 | Qwen3.5-4B、Qwen3.5-9B 与 9B LoRA 候选 |
| OCR、图文匹配 | PP-OCRv6、SigLIP 2 |
| 视觉质量、篡改与 AIGC | MediaPipe Face Landmarker、IML-ViT、CO-SPY、AIDE |
| 宣称检索、评论向量 | BGE-M3、bge-reranker-v2-m3 |

仓库只提供集成代码、版本锁、配置和自建联调数据，排除大模型权重、私有真实人脸、真实评论原文与私人交接包。候选模型的代码、权重及训练数据许可分别核对，按需从上游获取。详见[模型清单](MODEL_MANIFEST.md)和[数据卡](DATA_CARD.md)。

## 快速上手

### Level 1 · 无 GPU 的本地演示

准备 Git、Python 3.11、Node.js 24 和 pnpm 11.20.0。演示样例随源码提供。首次安装 CPU 依赖的用时取决于网络。Windows 可在仓库根目录执行以下命令，同一 Python 环境也用于后续后端命令。

```powershell
python -m venv .venv
. ./.venv/Scripts/Activate.ps1
python -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-ci.txt
```

打开两个终端。第一个终端在仓库根目录使用刚准备好的 Python 运行后端。

```powershell
python -m uvicorn services.api.app:app --host 127.0.0.1 --port 18080
```

第二个终端从仓库根目录启动前端。

```powershell
cd web
pnpm install --frozen-lockfile
pnpm dev
```

打开 [本机演示](http://127.0.0.1:5173)，进入「体验演示案例」。仓库含 [12 组合成 smoke Case](data/cases/)，页面提供其中四组快捷样例。默认 `local_fixture` 使用固定证据输出，可体验 UI、接口及持久化流程。API 状态见 [健康检查](http://127.0.0.1:18080/health)。

安装前端依赖后，也可从根目录用统一入口启动两端。该入口将演示 SQLite 和产物放到忽略的 `artifacts/demo_stack/`。

```powershell
python scripts/run_demo_stack.py --preflight-only
python scripts/run_demo_stack.py
```

### Level 2 · 本地和服务器模型部署

`local_fallback` 按配置调用本地模型和证据模块。服务器侧 `server_standard` 使用独立环境与推理配置。`Qwen3.5-9B + LoRA` 候选需要按部署文档显式启用并核对权重、配置和模型锁。根目录的 FastAPI 默认入口直接接受 `local_fixture` 与 `local_fallback`。[部署配置](configs/deployment/README.md) · [环境与依赖要求](docs/环境与依赖要求.md) · [服务器实验合同](docs/服务器实验合同.md)

## 仓库结构

| 路径 | 内容 |
| --- | --- |
| [src/](src/) | Agent 编排、模块适配、数据合同和发布审计 |
| [services/](services/) | FastAPI 核验服务 |
| [web/](web/) | React 19、TypeScript 和 Vite 前端 |
| [configs/](configs/) 与 [models/](models/) | 部署模板、运行配置和模型版本锁 |
| [data/](data/) | 自建联调样例、数据清单与知识库快照 |
| [scripts/](scripts/) 与 [tests/](tests/) | 启动、验证、打包与回归测试 |
| [docs/](docs/README.md) | 架构、操作说明、数据合规与赛事历史 |

## 开发验证

从仓库根目录执行 Python 检查，再进入前端目录执行测试、Lint 和构建。

```powershell
python -m ruff check src services scripts tests
python -m mypy src services
python -m pytest tests scripts/server_dataset_pack/test_build.py -q -ra
cd web
pnpm test
pnpm lint
pnpm build
```

完整测试依赖、历史训练复验边界和 PR 要求见[贡献指南](CONTRIBUTING.md)。安全问题应走[私下报告渠道](SECURITY.md)。

## 已知局限

- 未校准的模型分数仅作风险线索，不能解释为造假概率。图文相符也无法证明产品功效。
- 12 组合成 smoke Case 用于工程联调，缺少真实域对照与像素级金标准，无法支撑准确率、误报率或泛化结论。
- 模块启用状态、输入质量、压缩及转码会影响证据可用性。证据不足或关系不确定时，报告会保留这些状态。

[文档导航](docs/README.md) · [赛事开发历史](docs/archive/competition-progress-log-20261018.md) · [发布前清单](docs/open-source-release-checklist.md) · [Apache License 2.0](LICENSE)

TrustLens 贡献者原创代码按 Apache-2.0 提供。上游模型、资料、展示中的第三方标识和素材遵循各自权利声明。
