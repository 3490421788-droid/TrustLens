# INT-M2 IML-ViT 图像篡改定位统一调度接入

- 日期：2026-09-11
- 分支：`integration/INT-M2-UNIFIED`
- 来源：`b/B-VISION-01@cf2bb37`
- 状态：独立 Adapter 已迁入、事务补强、统一调度和本机真实模型冒烟通过；成员 A 独立复核门禁仍保留。

## 接入与补强

1. 迁入 IML-ViT 隔离 worker、正式 Evidence 1.1 Adapter、CLI、测试和原始实施记录。
2. Adapter 在发布前先根据内存中的 mask/raw 字节构造并校验 Evidence，正式发布后逐项重算 SHA-256；注入式改写会触发 `DATA_INTEGRITY` 并回滚整个 Artifact 目录。
3. CLI 改为复用统一多目标发布事务，Evidence JSON、可选运行指标 JSON 和 Artifact 目录共同提交或共同回滚；覆盖写入先保留备份，提交点后再清理。
4. `local_fallback` 增加默认关闭的 IML-ViT 开关、隔离 Python、源码根和 checkpoint 配置。运行前要求解释器、干净且锁定 commit 的源码以及锁定哈希权重同时存在。
5. 统一调度顺序为 OCR → FACE → IML-ViT → RAG → 可选 AIGC/评论 → XMODAL。IML-ViT Evidence 与 MediaPipe、CO-SPY、AIDE 同属 `image_forensics`，报告保留每条 Evidence，不覆盖已有结果。
6. 跨模态启用时会收到同一 Run 的 IML-ViT Evidence 临时快照；掩码响应、0.5 阈值和阈值面积明确保留为未校准排序信号，不解释为篡改概率。

## 验证结果

- IML-ViT/INT-M2/真实调度定向：32 passed。
- Python 全仓：479 passed。
- 本轮变更文件 Ruff check 与 format：通过。
- 新增安全测试验证发布后 mask 被改写时，哈希复核失败并删除本次 Artifact 目录。

## 本机真实模型冒烟

- 隔离环境：Python 3.8.20，PyTorch 1.13.1+cu117，CUDA 可用。
- GPU：NVIDIA GeForce RTX 4060 Laptop GPU。
- 源码 commit：`07dd2be0f4ea27a5c97c9fa5ffbe236733833eac`，工作树干净。
- checkpoint SHA-256：`9da3d79187fc21841e2b4aa235364187aacb6de6ead6dfd9be2f77ffc278d52d`。
- 输入：`case_smoke_001/img_after`。
- 正式结果：`relation=supports`，mask 最大响应 `0.9973426461219788`，阈值以上面积占比 `0.03746223449707031`。
- mask SHA-256：`f0d63325a99034a6c8f8b84d96af2c1e5fd82cd25398b85fcea122f32faacf96`。
- raw SHA-256：`3e2cc41ab96aa99cd342f59b2616e927aeac7f1ec3d76a43309f8682e985571c`。
- 推理延迟 `2949.789 ms`，含子进程启动总耗时 `13473.405 ms`，峰值显存 `2757.988 MiB`。

产物位于 `.gitignore` 排除的 `artifacts/`，不提交第三方权重、绝对运行路径或本机指标。掩码目视可见高响应主要集中在边缘与局部高对比区域；本次只证明模型与合同链可运行，不能据此声称定位准确率、Pixel-IoU、Pixel-F1 或美妆域泛化能力。checkpoint 权重许可未单独声明，不进入最终源码 ZIP。

## 剩余门禁

1. 成员 A 对当前集成提交做独立代码与真实产物复核。
2. 恢复 PP-OCR、MediaPipe、跨模态等缺失路径后完成一次真实 HTTP 多链联合验收。
3. 使用正式标注集评估像素定位指标；在此之前不把单案例响应写成检测效果结论。
