# 双图运行环境与不透明 PNG 兼容修复

日期：2026-10-18。起点为 `main@c8fa789c` 加本轮长文本与报告阅读修改。

## 原因

用户选择前后双图后，两次分析在运行环境检查阶段返回 `MODEL_NOT_AVAILABLE`。本次服务器配置仅覆盖单图 OCR 和 9B 跨模态链，没有显式 Face 路径；Linux 因而沿用了 Windows 本机默认路径。最小发布包也遗漏了已经在仓库中的 `scripts/run_mediapipe_adapter.py`。

服务器已存在冻结的 Face Task，3,758,596 bytes，SHA-256 为 `64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff`。四个现有 Python 环境均未安装 MediaPipe。补齐独立环境后还发现最小系统镜像缺少 `libGLESv2.so.2` 和 `libEGL.so.1`。

环境可用后的输入诊断确认，两张图分别能检测到一张人脸，但均为 RGBA，alpha 范围是 `[255,255]`，无需 EXIF 旋转。原 RGB 严格检查将这种完全不透明 PNG 拒绝。这是第二处兼容问题，并非用户需要重新拍摄图片。

## 修改范围

- 新增 `requirements-face.txt`，在单独环境固定 MediaPipe 0.10.35、OpenCV contrib 4.10.0.84、NumPy 2.3.5、Pillow 12.3.0、Pydantic 2.13.4 与 Matplotlib 3.11.1。复用已有离线依赖；没有安装到 OCR 或 9B 环境。
- Ubuntu 官方 jammy 的 `libegl1` / `libgles2` 1.4.0-1 与系统已有 libglvnd 匹配；按官方 Packages SHA-256 核对后仅解包到会话独立目录，由 Face 专用解释器包装器提供动态库路径。没有修改系统包或 9B 动态库路径。
- 渲染器支持成对的 `--face-python` / `--face-task-model` 绝对路径；缺一项或使用相对路径时在写配置前失败。默认单图模板及 1/5 次预算不变。
- 允许 alpha 全为 255 的 RGBA。后端仅读取原文件，在内存中移除无显示作用的通道，RGB 值、尺寸、坐标和原文件 SHA-256 不变；源图转换记录进入 transform_chain，原始诊断 JSON 记录两张图的输入模式与处理策略。
- 兼容路径使用 `mediapipe_pair_opaque_rgba_pipeline_v4`。原 RGB 路径仍用 v3；真正透明、灰度、需 EXIF 旋转、哈希不符及人脸数量不适用仍拒绝。没有跳过 Face、放宽 9B 冻结合同或改写训练结果。
- 用户报告增加人脸比较和人脸数量失败的普通中文说明；原始数值、证据、方法和局限继续保留。

## 验证和边界

后端定向测试分两组通过：81 项覆盖配置渲染、分析/API、候选次数与长文本；67 项覆盖 Face Adapter 与证据变换。前端 74 项、Lint、TypeScript/Vite 生产构建通过，仓库 Ruff 通过。

服务器在用户已上传的同一双图 Case 上直接运行真实 Face Adapter，成功生成 schema 1.1 Evidence、对齐诊断 PNG 和原始关键点 JSON；两份附件 SHA-256 再核对通过。原始图未改写，证据引用保留两张原图的哈希。该探针没有创建 API 分析，也没有调用 Qwen，不能称为完整双图 9B 端到端验收；几何差异图也不是独立鉴伪掩码或产品功效证据。

诊断保存在本轮服务器 `pair-runtime/`，包括安装清单、版本、官方系统包来源与哈希、最初环境/格式失败记录、原源码备份、修复回执和 `adapter-probe-r3/verification.json`。不提交权重、用户图片、SQLite 或凭据。

原 API 会话已有 5 次尝试（2 次长文本失败、1 次单图成功、2 次双图环境失败），失败计数不撤销。恢复服务时明确开启下一轮有限会话，继续复用原数据库、材料与附件根，保留旧日志，不自动重试整条 9B 分析。完整双图报告仍需用户在原入口重试后按实际 Run / Evidence 验收。
