# 9B 集成分支合并验证

来源：`fix/single-image-xmodal-integration-20261015@dbd8de0645cdb729e65be7f5fb60020ae2e4a3fb`，基线为 `main@78cf6e310005b418cf1bd17b849f6764234920c7`，四个提交可快进合并，无冲突。

合入内容包括单图 Face 不适用后的跨模态调度、冻结 Qwen3.5-9B epoch1 LoRA 候选加载、生成审计、有限连续演示预算和部署模板。真实验收记录沿用原提交与原始证据，不将本轮 CPU 检查表述为新的真实模型验收。IML-ViT 真实掩码／热力图及异步进度仍未在本轮补验。

## 合并补修

候选加载器对 PEFT 使用运行时惰性导入，真实推理仍调用同一个 `PeftModel.from_pretrained`，保留基座、适配器路径与哈希验证、`is_trainable=False`、`eval()` 和解码预算。CPU CI 不需要为静态导入解析安装 PEFT；真实 9B 环境仍须具备已验收依赖。新增加载器装配回归仅使用替身，不创建 GPU 张量或读取权重。

根 README 明确 9B 启动入口：在目标环境按 `configs/deployment/README.md` 渲染配置，再用 `scripts/run_candidate_api.py` 选择 `settings.default.json`（一次）或 `settings.demo5.json`（五次）。两者均显式选择 9B；普通网页用户无需选择模型。保留通用 API 的本地保底默认值。

## 本地验证结果

- API 与 PPOCR／跨模态／候选适配器定向回归：254 项通过；PEFT 补修后候选器 18 项通过，包含新增装配回归。
- 前端：64 项通过，ESLint 与 TypeScript/Vite 构建通过。
- Ruff 全范围检查通过；涉及 API、回放及变更适配器的 Mypy 22 个文件通过。本机全量 Mypy 尚缺 MediaPipe 包解析条件；现有 CI 独立安装该可选包。
- 两种配置 dry-run 分别返回分析预算 1 和 5，均保持生成尝试数 1、512 新 token，`models_loaded=false`、`listening_service_started=false`。本地渲染使用隔离检查路径，不作为服务器可用资产证明。
- 本地全仓测试未取得通过结果：第一次中途出现 Windows native exception；随后 fail-fast 定位到 partial clone 未缓存冻结 Git 对象 `03ac4e6b...:scripts/claim60_model_decoder.py`。仅补齐该历史代码缓存、不改冻结引用后，对应组 5 项通过、2 项 CUDA 检查跳过。
- 原 `main@78cf6e3` 的 GitHub CI `38678660920` 为 success。合并前另行通过修复分支上的干净 CPU CI 检查完整仓库；本次 CI 最终状态以 GitHub 运行记录与任务交付回执为准，不沿用旧 main 的结果代替。

本轮不启动 API、Vite、远程 GPU 服务器或实际模型，不修改冻结权重、真实输入、原始运行证据和无关未跟踪文件。
