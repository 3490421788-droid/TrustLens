# 本地执行产物目录

`artifacts/` 保存可重新生成、包含本机路径或体积较大的验证产物。除本说明外，目录内容默认不进入 Git。

当前主要类别：

- `model_stability/`：四个视觉组件的 20 次原始稳定性报告；
- `mediapipe_adapter_smoke/`、`mediapipe_case_matrix_*.json`：MediaPipe 正式 Adapter 的单例和 12 Case 矩阵结果；
- `submission_smoke_v1/`、`trustlens_smoke_v1.zip`：从 12 Case 生成的赛事建议格式包；
- `*_validation*.json`：数据、哈希和解码校验报告；
- `case_smoke_*/`、`pair_001_smoke/`：Evidence 引用的对齐图等本地模型产物。

规则：

1. 不在此目录保存令牌、密码、SSH 私钥或未脱敏个人数据；
2. 日志中如含绝对路径，只能保留本地，不提交；
3. 需要引用某份产物时，在实施记录中登记文件名和 SHA-256；
4. 冻结包默认拒绝覆盖；新版本使用新目录或新文件名；
5. 清理前先确认对应实施记录已经保存必要统计和哈希。
