# MacBERT-base 首训候选冻结记录

## 冻结对象

- 模型：`hfl/chinese-macbert-base`
- Hugging Face revision：`a986e004d2a7f2a1c2f5a3edef4e20604a974ed1`
- 官方代码仓库 commit：`9a72882bf097fb2edd2ea5adeb4e0330b374ac2c`
- 本机别名：`$TRUSTLENS_MODEL_ROOT/macbert-base-a986e004`
- 实际缓存位置：`/path/to/workspace/private_model_cache/macbert-base-a986e004`
- 精确成员：10 个
- 总大小：411,993,325 bytes
- 主权重：411,582,858 bytes，SHA-256 `db0506d985574b80c33eec1cf13bd4c130585568753175871095ca13dbad9e23`

完整成员、下载 URL、大小和 SHA-256 见 `models/member-b-claim-training-model.candidate.lock.json`。Flax 与 TensorFlow 权重不在最小 PyTorch 训练候选集合内。

## 许可边界

官方 GitHub 固定 commit 的 LICENSE 为 Apache-2.0；HF 固定 revision 模型卡声明 `apache-2.0`。上游同时说明其无权公开预训练语料，因此本项目不包含该语料，且不能把模型卡许可误写为对预训练语料来源与条款的独立验证。

当前状态仅为 `CANDIDATE_ASSETS_VERIFIED_PENDING_INDEPENDENT_LICENSE_REVIEW`。权重不进入 Git、Git LFS、公开提交包或私有回传 ZIP；A 对内部比赛训练用途作独立许可裁决前不得加载训练。

## 验证

冻结目录经 `scripts/validate_claim_training_model_snapshot.py` 验证：10/10 精确成员、大小与 SHA-256 通过，符号链接/Windows reparse、额外/缺失成员、许可状态扩张和内容篡改失败关闭。专项 6 passed。

本轮相关训练/模型/总账联合专项 43 passed；Python 全仓 917 passed、1 xfailed、1 个既有 Windows GBK 子线程读取 warning。
