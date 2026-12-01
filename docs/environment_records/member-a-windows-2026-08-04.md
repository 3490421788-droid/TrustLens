# 成员 A Windows 环境记录

> 验证日期：2026-08-04
> 补登日期：2026-08-05
> 仓库提交：`809a9cb`
> 结论：A 侧依赖安装、基础计算、PP-OCRv6 CPU 冒烟和本机硬件基线均已登记；仍有三项运行约束和一项仓库既有质量问题，见下文。

## 1. 环境基线

| 项目 | 实测值 |
|---|---|
| Conda | Miniforge `26.3.2`，`auto_activate_base=false` |
| 环境 | `trustlens-a-py311`，`/path/to/miniforge3/envs/trustlens-a-py311` |
| Python / pip | `3.11.15` / `26.2` |
| Node.js / pnpm | `24.18.0` / `11.20.0` |
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU，8188 MiB |
| NVIDIA 驱动 | `572.70`，驱动报告 CUDA `12.8` |
| 操作系统 | Windows，注册表 ProductName `Windows 10 Home China`，DisplayVersion `25H2`，build `26200.8875` |
| CPU / 内存 | AMD Ryzen 9 7945HX with Radeon Graphics / `15.69 GiB` |
| PyTorch | `2.11.0+cu128`，CUDA 可用，GPU tensor 冒烟通过 |
| PaddlePaddle / PaddleOCR | `3.3.0` / `3.7.0`，Paddle CPU 自检通过 |

操作系统与 CPU 取自本机注册表，物理内存取自 .NET `ComputerInfo.TotalPhysicalMemory`；以上为 2026-08-05 补测值，不从需求文档或另一台机器反推。

模型和数据统一位于非 C 盘：

```text
TRUSTLENS_DATA_ROOT=/path/to/trustlens/data
TRUSTLENS_MODEL_ROOT=/path/to/trustlens/models
PADDLE_HOME=/path/to/trustlens/models/paddle
PADDLE_PDX_CACHE_HOME=/path/to/trustlens/models/paddlex
HF_HOME=/path/to/trustlens/models/huggingface
MODELSCOPE_CACHE=/path/to/trustlens/models/modelscope
```

这些变量已写入 Conda 环境变量配置；项目运行变量另写入不入库的 `.env.local`。

## 2. 验收结果

| 检查 | 结果 |
|---|---|
| `python --version` | PASS，`3.11.15` |
| `python -m pip check` | PASS，`No broken requirements found.` |
| `conda doctor -n trustlens-a-py311` | PASS，六项健康检查全部通过 |
| FastAPI/Pydantic/Paddle/PaddleOCR/Torch 导入 | PASS，按下述安全导入顺序分别验证 |
| `paddle.utils.run_check()` | PASS，PaddlePaddle 在 CPU 上工作正常 |
| PyTorch CUDA | PASS，CUDA build `12.8`，识别 RTX 4060 并完成 GPU tensor 冒烟 |
| PP-OCRv6 medium CPU 推理 | PASS，测试图识别为 `TRUSTLENS 2026 SPF50+`，得分约 `0.99956` |
| `python -m pytest -q` | PASS，`4 passed` |
| `ruff format --check scripts tests` | PASS，4 个文件格式正确 |
| `ruff check scripts tests` | FAIL，仓库既有 10 项：4 项 import 排序、6 项 `TRY004`；不属于环境安装修改范围 |

PP-OCRv6 权重已下载至：

```text
/path/to/trustlens/models/paddlex/official_models/PP-OCRv6_medium_det
/path/to/trustlens/models/paddlex/official_models/PP-OCRv6_medium_rec
```

## 3. 已验证运行约束

1. PP-OCRv6 medium 在本机 Paddle `3.3.0` 的默认 oneDNN 路径会触发 `ConvertPirAttribute2RuntimeAttribute` 未实现错误。CPU Adapter 必须显式使用 `enable_mkldnn=False`；关闭后真实推理通过。
2. Windows 同一 Python 进程若先裸导入 `paddle`、再导入 `torch`，Torch `shm.dll` 会报 `WinError 127`。`torch -> paddle`、Torch 单独、Paddle 单独和 `paddleocr -> torch` 均通过。应用必须先初始化 Torch，或将 OCR 与 Torch Adapter 分进程，后续用回归测试固定该约束。
3. 当前 Windows PowerShell 为默认 Restricted 且未初始化 Conda profile。环境可通过 Miniforge Prompt、`activate.bat` 或 `conda run -n trustlens-a-py311 ...` 使用；是否把当前用户策略改为 `RemoteSigned` 必须由用户单独批准。

## 4. 本机日志

本机 UTF-8 日志保存在 Git 忽略的 `logs/environment/`：

| 文件 | SHA-256 |
|---|---|
| `member-a-install-2026-08-04.log` | `1D6DFA4F18D869EA0F1AABC09C50460D5E4D4D5BA46010A7F7FEF97E3EBDB19C` |
| `member-a-pip-freeze-2026-08-04.txt` | `3DA439F59989041DBFBCF84706700AC8E1B52D9170FCB2C901CB5457F3F0662C` |
| `member-a-pip-check-2026-08-04.txt` | `62A7BED1B63F3145E4A1F662DB6DE145FCC24A75271861405B20D49DF601B4EE` |

成员 A 的操作系统、CPU、内存和 Node.js/pnpm 已补登，成员 B 的独立环境记录也已提交并完成 Node.js 基线对齐；`GATE-LOCAL` 于 2026-08-05 标记为 `DONE`。
