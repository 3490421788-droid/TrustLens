# 成员 B 视觉组件本地稳定性记录

> 验证日期：2026-08-05
> 输入：`pair_001` 的全合成 before/after 素材
> 结论：MediaPipe、IML-ViT、CO-SPY 和 AIDE 均完成20次连续运行，零失败且同一组件的20次原始输出摘要一致；本记录不是正式 Evidence、准确率评测或服务器验收。

## 1. 运行合同

公共入口为 [`scripts/run_b_model_stability.py`](../../scripts/run_b_model_stability.py)，公共计时与报告逻辑为 [`scripts/model_stability_core.py`](../../scripts/model_stability_core.py)。每个组件遵守以下规则：

1. 在对应隔离环境中加载模型一次；
2. 先执行2次预热，再执行20次计时前向；
3. GPU 组件在每次计时前后同步 CUDA；
4. 报告记录原始输入文件 SHA-256、模型权重 SHA-256、源码 commit、预处理链、延迟、显存、失败和输出指纹；
5. 输出类型固定为 `internal_raw_model_stability_not_evidence`，不包含正式 `case_id`、`run_id`、`evidence_id` 或 `risk_score`；
6. 原始 sigmoid/softmax 只用于复跑比对，未经过美妆域校准，不称为风险概率。

## 2. 实测结果

| 组件 | 环境 | 完成/请求 | 失败 | P95 前向延迟 | 峰值已分配显存 | 输出指纹数 | 结果 |
|---|---|---:|---:|---:|---:|---:|---|
| MediaPipe Face Landmarker | Python 3.11.15 / MediaPipe 0.10.35 / CPU | 20/20 | 0 | 16.3841 ms | 不适用 | 1 | before/after 均为1张人脸、478点、1个变换矩阵 |
| IML-ViT | Python 3.8.20 / Torch 1.13.1+cu117 | 20/20 | 0 | 345.8789 ms | 2757.988 MiB | 1 | 输出 `[1,1,1024,1024]` 掩码摘要 |
| CO-SPY ProGAN fusion | Python 3.11.15 / Torch 2.11.0+cu128 | 20/20 | 0 | 43.5106 ms | 1667.625 MiB | 1 | 原始 sigmoid `0.99738377` |
| AIDE | Python 3.10.19 / Torch 2.0.1+cu118 | 20/20 | 0 | 95.2530 ms | 3632.059 MiB | 1 | 原始 softmax `[0.23673633, 0.76326364]` |

所有模型文件哈希均与 `models/member-b-models.lock.json` 的锁定值一致。IML-ViT、CO-SPY 和 AIDE 的上游源码 commit 也与锁定记录一致。

## 3. 输入哈希与 MediaPipe 双图责任

MediaPipe 报告同时记录两张原始图片：

| target_id | role | SHA-256 |
|---|---|---|
| `img_before` | before | `0914cdd118ae67816d0ba501913368618a046b5351508be14cf97adb1418d6c3` |
| `img_after` | after | `ff11b9ae7a2f368fbcf27fd8e1d529a689a32e167bf66506dbd8266e5884ee8b` |

这验证了 B 侧能够同时保留 before/after 两个结构化来源。A-SCHEMA-01 合并后，正式 MediaPipe Adapter 必须把这两个输入转换为不重复且通过 CaseImage 哈希校验的 `SourceReference`；主要 `target_id` 的 `input_sha256` 仍由通用 Schema 校验。

## 4. 本机原始报告

以下 JSON 保存在 Git 忽略的 `artifacts/model_stability/`：

| 文件 | SHA-256 |
|---|---|
| `mediapipe-pair001-2026-08-05.json` | `51F543EB4B60D0E1D97F45DB051D78746F8E9A55D78ED294B0C53DF9463BA6B8` |
| `iml-vit-pair001-2026-08-05.json` | `10F23C80FEA3B50449FD7AF14226CD480CCD4E199499C34B8D7042AA2A3E41B6` |
| `co-spy-pair001-2026-08-05.json` | `78C9EA3600C99FE74786525316C76C2E4E251C77DB60E3C68B3DC456C5B7303E` |
| `aide-pair001-2026-08-05.json` | `BF89AC1B70F3F7411DFB6A214B6DF05C9E825D09200428A72519F3971DF9F84D` |

## 5. 能力边界与下一步

- 延迟只包含预处理完成后的热模型前向，不包含进程启动、模型加载、文件读取、哈希和正式 Evidence 序列化；
- 只测试一个全合成固定样本，不能据此得出准确率、泛化性或真实世界性能结论；
- AIDE 上游 TorchVision 0.15 的 Resize 当前使用 `antialias=None`，报告已显式登记，升级 TorchVision 后必须重新验证；
- `B-FACE-01`、`B-VISION-01` 和 `B-AIGC-01` 仍不能标记完成：后续还需接入 A Schema、生成合法 Evidence、覆盖失败状态和多案例，并在服务器标准档重新执行验收。
