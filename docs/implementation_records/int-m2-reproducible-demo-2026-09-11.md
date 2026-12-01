# INT-M2 可重复八模块演示记录（2026-09-11）

## 目标

将手工设置二十余个环境变量的真实演示流程收敛为一份本地配置，并保证重复运行同一 Case 时不会因数据库已有记录而无条件失败。

## 实现

- `scripts/run_real_http_smoke.py` 新增 `--env-file`，按 UTF-8 加载 dotenv；进程环境变量仍优先，便于临时覆盖。
- 新增 `configs/int_m2_full.example.env`，登记本机已验证的 J 盘 Python、模型、源码、知识库与输出路径，不含密码、token、SSH 主机或私钥。
- `configs/*.local.env` 进入 Git 忽略规则，演示机复制后可安全调整本地路径。
- 启动前一次性检查 Case 是否位于配置的 `TRUSTLENS_DATA_ROOT/<case_id>/case.json`，并汇总报告所有启用模块缺失的 Python、模型、checkpoint 或源码目录。
- 若数据库已存在同 `case_id`，runner 读取并比较完整 Case 合同；内容完全一致时复用并创建新 Run，内容不同时报 `HTTP_SMOKE_CASE_CONFLICT`。
- runner 新增 `--preflight-only`：完成同一组 Case、运行档、启用依赖及 PP-OCRv6 完整文件集哈希检查后输出 `DEMO_PREFLIGHT_PASSED` 和 `OCR_REVISION` 并退出，不初始化模型或创建 Run；非预检模式继续强制要求 `--output`。
- env 文件进入 Pydantic 配置加载前先执行安全扫描：拒绝 token/password/private-key 等非空敏感键、嵌入私钥材料和含账号凭据的数据库 URL；诊断只给行号与键名，不回显值。
- HTTP Evidence 响应在逐条合同校验前先强制为 JSON 数组，异常形状不再被误当作可迭代 Evidence 集合。

## 真实复跑

使用 `configs/int_m2_full.example.env` 与已有 `case_smoke_001` 完成真实 HTTP 复跑：

- Run：`run_9917ef9cffcd4f9a9bcb83aee428a6ac`；
- 状态：`completed`；耗时 257716 ms；
- 8 个模块、8 份 Evidence、14 个 Artifact、fallback 0；
- OCR revision：`paddleocr==3.7.0:lock=04a074321e53291ffb4e6a8e43823dbfc8c8527331390a2b25e3ee3972643147:files=11`；
- 评测入口再次验证合同、交叉引用和 14 个 Artifact SHA-256，工程可靠性 `passed`。

报告仍为 `insufficient`，风险排序分 0.9973837733；该分数未校准，不是造假概率。运行快照和模型产物位于 Git 忽略的 `artifacts/`，未进入提交。

## 本次预检验证

- 使用当前 J 盘 `configs/int_m2_full.example.env` 与 `case_smoke_001` 执行 `--preflight-only`，返回 `DEMO_PREFLIGHT_PASSED`；OCR revision 为 `paddleocr==3.7.0:lock=04a074321e53291ffb4e6a8e43823dbfc8c8527331390a2b25e3ee3972643147:files=11`，未启动模型推理。
- runner 专项 10 项通过；Python 全仓 546 项通过。
- 全仓 Ruff 通过；runner 隔离 mypy 通过；提交包、OpenAPI 与脚本入口相关 34 项测试通过。
