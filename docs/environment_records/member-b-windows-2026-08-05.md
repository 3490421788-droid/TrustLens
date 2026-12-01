# 成员 B Windows 环境记录

> 验证日期：2026-08-05
> 仓库基线提交：`4652b87`
> 结论：B 侧基础依赖、六项模型组件、四套环境（基础环境加三套模型隔离环境）、CUDA 推理、文件哈希和 Node.js 基线均已验证；仍有 Conda 文件清单提示、模型许可与分数校准约束，见下文。

## 1. 环境基线

| 项目 | 实测值 |
|---|---|
| Conda | Anaconda `25.5.1`，`auto_activate_base=true` |
| B 基础环境 | `/path/to/anaconda/envs/trustlens`，Python `3.11.15` / pip `26.2` |
| IML-ViT 环境 | `/path/to/trustlens/envs/iml-vit`，Python `3.8.20` / pip `24.2` / PyTorch `1.13.1+cu117` |
| CO-SPY 环境 | `/path/to/trustlens/envs/co-spy`，Python `3.11.15` / pip `24.0` / PyTorch `2.11.0+cu128` |
| AIDE 环境 | `/path/to/trustlens/envs/aide`，Python `3.10.19` / pip `24.2` / PyTorch `2.0.1+cu118` |
| Node.js / pnpm | `24.18.0` / `11.20.0`；已对齐项目文档基线 |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU，8188 MiB |
| NVIDIA 驱动 | `610.88`；B 基础环境 CUDA build `12.8`，GPU tensor 冒烟通过 |
| 操作系统 | Microsoft Windows 11 家庭中文版，`10.0.26200`，build `26200` |
| CPU / 内存 | AMD Ryzen 9 7945HX with Radeon Graphics / `31.21 GiB` |
| PowerShell | CurrentUser 执行策略 `Undefined` |

模型、源码、数据和产物统一位于非 C 盘：

```text
TRUSTLENS_DATA_ROOT=/path/to/workspace/competition-of-loreal/data
TRUSTLENS_MODEL_ROOT=/path/to/trustlens/model_cache
TRUSTLENS_INFERENCE_BASE_URL=http://127.0.0.1:18080
MODEL_SOURCE_ROOT=/path/to/trustlens/model_sources
MODEL_ENV_ROOT=/path/to/trustlens/envs
```

前三项为不入库的 `.env.local` 配置；后两项是本机目录约定。模型文件约 `13.53 GiB`，三套隔离环境约 `15.13 GiB`；验证时 J 盘剩余约 `192.54 GiB`。

## 2. 验收结果

| 检查 | 结果 |
|---|---|
| 四个环境 `python --version` 和 CUDA | PASS，版本与模型锁定记录一致，均能识别 RTX 4060 |
| 四个环境 `python -m pip check` | PASS，均为 `No broken requirements found.` |
| `conda doctor` | IML-ViT PASS；其余三个环境已登记，但 pip/setuptools 经 pip 升级、修复或兼容降级后与原 Conda 文件清单不同，详见第 3 节 |
| MediaPipe Face Landmarker | PASS，测试素材检测到 1 张人脸、478 个关键点和 1 个变换矩阵 |
| IML-ViT | PASS，权重严格加载无缺失/多余参数，1024×1024 CUDA 掩码前向通过，峰值显存 `2.697 GiB` |
| CO-SPY | PASS，ProGAN 语义、伪迹和融合完整离线推理通过，峰值显存 `1.629 GiB` |
| AIDE | PASS，权重严格加载无缺失/多余参数，单图 CUDA 前向通过，峰值显存 `3.547 GiB` |
| BGE-M3 | PASS，中文向量 CUDA 冒烟通过 |
| bge-reranker-v2-m3 | PASS，中文证据重排 CUDA 冒烟通过 |
| 模型文件完整性 | PASS，`12/12` 个文件的字节数和 SHA-256 与锁定清单一致 |
| `python -m pytest -q` | PASS，`4 passed` |
| `ruff format --check scripts tests` | PASS，4 个文件格式正确 |
| `ruff check scripts tests` | FAIL，仓库既有 10 项：4 项 import 排序、6 项 `TRY004`；不属于本次环境与模型配置修改范围 |

模型权重统一位于：

```text
/path/to/trustlens/model_cache/mediapipe-face-landmarker
/path/to/trustlens/model_cache/iml-vit
/path/to/trustlens/model_cache/co-spy
/path/to/trustlens/model_cache/aide
/path/to/trustlens/model_cache/bge-m3
/path/to/trustlens/model_cache/bge-reranker-v2-m3
```

## 3. 已验证运行约束

1. IML-ViT、CO-SPY 和 AIDE 的上游 Python、PyTorch、TorchVision 与 Transformers 接口不同，必须继续使用三套隔离环境，不能并入 B 基础环境。
2. CO-SPY 上游调用依赖 Transformers 4.x 的 CLIP 返回接口，因此隔离环境固定为 `transformers==4.46.3`；B 基础环境的 Transformers 5.x 不用于直接运行该上游代码。
3. `conda doctor` 在中文 Windows 默认 GBK 输出下会因健康标记字符编码报错，使用 UTF-8 重跑后可正常给出报告。基础环境的 pip/setuptools、CO-SPY 的 pip 和 AIDE 的 setuptools 曾由 pip 修复或降级，故与原 Conda 包文件清单不同；`pip check`、导入和真实模型推理均通过，但后续不得用 Conda 强制覆盖这些文件。
4. 模型原始 softmax 或融合分数尚未用美妆域数据校准，当前只能记为原始模型分数，不能直接称为业务风险概率或最终置信度。
5. IML-ViT、AIDE、MediaPipe Task 和 CO-SPY 的 CLIP 底座存在权重许可未单独声明或训练数据待复核项。允许本地研究和比赛验证，不把权重提交到 Git，也不在许可明确前随 ZIP 再分发；AIDE 的 Chameleon 数据未下载、未打包。
6. vLLM 属于 Linux 服务器独立服务，未安装到 Windows；这不是本地 B 模型环境缺项。Node.js 已对齐项目要求的 `24.18.0`，双机前端工具链不再存在该小版本差异。

## 4. 本机日志

本机 UTF-8 日志保存在 Git 忽略的 `logs/environment/`；模型锁定清单进入 Git，但模型权重不入库：

| 文件 | SHA-256 |
|---|---|
| `member-b-validation-2026-08-05.log` | `987FE4BA1C6CBC4A9EAE0C6183B3D95F9F29A07B13B8B36A28F82FD56FBE775C` |
| `member-b-pip-freeze-2026-08-05.txt` | `7496846F1DA919F2EC44FAD19740702296766D520313BB50C554C27909DF6096` |
| `models/member-b-models.lock.json` | `4971A3BDA37F3035EB7EDE27BAED417E3A831432769AE8253AE8A5238FA59C1E` |

成员 B 的 Windows 环境记录已完成，成员 A 的操作系统、CPU 和内存也已补登，B 侧 Node.js 已对齐项目基线；`GATE-LOCAL` 于 2026-08-05 标记为 `DONE`。
