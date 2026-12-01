# 成员 A 本地跨模态模型环境记录

> 日期：2026-08-09（Asia/Shanghai）
> 用途：`A-XMODAL-01` 本地真实 SigLIP 2 + Qwen3.5-4B 链

## 环境

```text
GPU：NVIDIA GeForce RTX 4060 Laptop GPU，8 GB
Python：3.11.15
Torch：2.11.0+cu128
Transformers：5.14.1
bitsandbytes：0.50.0
Pillow：12.3.0
Pydantic：2.13.4
```

模型统一位于仓库外的 `/path/to/trustlens/model_cache`，不进入 Git、Git LFS、PR 或交付包，不需要 API Key。

## 冻结模型

SigLIP 2：

```text
路径：/path/to/trustlens/model_cache/siglip2-so400m-patch14-384
repository：google/siglip2-so400m-patch14-384
revision：e8e487298228002f3d8a82e0cd5c8ea9c567f57f
文件：7
总字节：4,582,795,867
license：Apache-2.0
实际模型类：SiglipModel
```

Qwen3.5-4B 沿用 `models/member-a-rag-models.lock.json` 的完整冻结快照和 NF4 4bit 配置。

## 校验与运行

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\download_xmodal_models.py `
  --model-root /path/to/trustlens/model_cache `
  --verify-only
```

正式运行命令见 `scripts/run_xmodal_adapter.py --help`。本机真实 Case 使用 `case_smoke_011`，SigLIP 结束并释放后才加载 Qwen，运行无 OOM，Qwen `fallback_used=false`。

Transformers 对 SigLIP 配置中的旧 BOS/EOS 编号给出警告，但严格加载类、冻结载荷和真实输出均通过；Qwen 缺少可选 Triton/flash-linear-attention 快速路径时回退到 Torch 算子，这不是 TrustLens 业务 fallback。
