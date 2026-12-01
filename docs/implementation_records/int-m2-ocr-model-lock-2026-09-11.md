# INT-M2 PP-OCRv6 模型锁记录（2026-09-11）

## 问题

八模块真实 HTTP 联跑已通过，但 PP-OCRv6 Evidence 的模型身份仍为 `local-candidate`，且 `MODEL_MANIFEST.md` 标记模型文件未冻结。下载源使用可变的 ModelScope master 快照，单靠目录名无法复现实跑权重。

## 收口

- 新增 `models/member-a-ocr-models.lock.json`，冻结 `PP-OCRv6_medium_det` 6 个文件与 `PP-OCRv6_medium_rec` 5 个文件的相对路径、字节数和 SHA-256。
- `PaddleOCRBackend` 在导入和初始化 Paddle 前核验完整文件集合；缺失、额外文件、大小变化或哈希变化均拒绝加载。
- Evidence 的 `model_revision` 改为 PaddleOCR 版本、跨平台规范化锁内容 SHA-256 和文件数，不再使用 `local-candidate`；该身份不受 Git 的 LF/CRLF 转换影响。
- 模型文件继续保存在 `/path/to/trustlens/model_cache`，不进入 Git；锁文件只记录身份和许可事实。

## 验证

- 真实目录 11 个文件全部通过核验；规范化锁身份为 `04a074321e53291ffb4e6a8e43823dbfc8c8527331390a2b25e3ee3972643147`。
- 真实 `PaddleOCRBackend` 完成检测与识别模型初始化，健康状态 `ready`，未发生模型下载。
- 单元测试覆盖正确快照、额外文件与内容篡改三条路径。

## 合规边界

两个本地模型卡均声明 Apache-2.0，但训练数据限制与比赛最终再分发条款仍需提交前复核，因此 `MODEL_MANIFEST.md` 保持 `candidate`，本次不宣称 `approved`。
