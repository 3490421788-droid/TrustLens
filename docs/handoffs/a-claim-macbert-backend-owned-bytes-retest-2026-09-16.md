# A 定向复验：MacBERT backend P1-2 owned bytes

请固定 B 最终回传的完整产品 SHA，只复验 A `ce4725150084157552c10b1808d28f122c407a81` 中仍开放的 P1-2。P1-1 已为 `PASS/CLOSED`，精确两样本集合仍是 `APPROVED_RESTRICTED_AS_PROPOSAL_ONLY`，均不重审、不扩张；execution 继续 `NOT_AUTHORIZED`。

## P1-2 复验点

1. 确认模型锁、精确成员集合、reparse 边界、长度和 SHA-256 在取得进程自有 bytes 时完成；任一成员在读取瞬间被替换为不同字节，必须在运行依赖导入和 forward 前拒绝，`backward=0`、`optimizer_steps=0`。
2. 确认 tokenizer 由已验证的 `tokenizer.json` bytes 构造，配置由已验证的 `config.json` bytes 构造，权重由已验证的 `pytorch_model.bin` bytes 经 `io.BytesIO` 反序列化；上述 loader 不接收模型目录或成员路径。
3. 分别在 tokenizer 和权重 loader 调用时修改并恢复原磁盘成员，确认 loader 读取的仍是门禁已取得的批准 bytes，磁盘替换无法进入消费链。也请确认 owned mapping 不可改写，额外或缺失成员被拒绝。
4. 复跑 activation 未冻结和 identity 漂移负向探针，确认 P1-1 的失败关闭顺序未回归；不得通过测试注入真实 activation、真实模型执行或指标计算。

## 建议命令

```powershell
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py -q
/path/to/anaconda/envs/trustlens/python.exe -m pytest tests/test_claim_type_macbert_backend.py tests/test_claim_training_runner.py tests/test_claim_training_model_snapshot.py tests/test_claim_training_draft.py -q
/path/to/anaconda/envs/trustlens/python.exe -m ruff check scripts/claim_type_macbert_backend.py tests/test_claim_type_macbert_backend.py
```

请返回 P1-2 `PASS/CLOSED` 或 `CHANGES_REQUESTED/OPEN`、独立瞬时替换探针结果及完整 A 审核 SHA。即使通过，也只允许后续另做 execution activation proposal；不得实际加载真实权重、运行两样本、训练、计算指标或写 checkpoint。
