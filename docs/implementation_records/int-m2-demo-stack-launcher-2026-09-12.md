# INT-M2 本地 Demo 一键启停与统一预检（2026-09-12）

## 目标

将原来需要两个 PowerShell 分别启动 FastAPI 和 Vite 的步骤收敛为一个受控入口，优先
提升现场演示的可运行性与故障可见性。本任务不更改模型判断、融合规则或正式指标。

## 实现

- `src/demo/stack_launcher.py`：机器可读工具链/路径/端口预检、API/Web 健康等待、
  子进程早退检测，以及只清理由当前启动器创建的子进程。
- `scripts/run_demo_stack.py`：统一 CLI；默认启动明确标记为 `local_fixture` 的开发闭环，
  传入 `--env-file` 时强制同时提供 Case 并复用现有真实模型预检。
- `web/vite.config.ts`：代理目标可从仅供构建配置使用的 `TRUSTLENS_API_TARGET` 注入，
  因而端口冲突时可以显式选择其他 API 端口；该值不包含凭据。

## 失败关闭边界

1. Python 必须为 `>=3.11,<3.13`，Node 主版本必须为 24，pnpm 必须为 11.20.0。
2. 当前机器 Node 为 24.15.0，与已记录的 24.18.0 验证基线存在补丁漂移；预检将其
   输出为明确 warning。主版本偏离、pnpm 偏离、依赖或仓库路径缺失均为 error。
3. 默认检查 18080/5173 是否可绑定，不接管或终止已有服务。发现 5173 被 9 月 11 日
   已有 Vite 占用后，本轮使用 `--web-port 5174` 验证，没有触碰原进程。
4. Windows 上不通过 pnpm 父进程间接启动 Vite，而是直接启动仓库内锁定的
   `node_modules/vite/bin/vite.js`，确保退出时可以回收实际监听进程。
5. API 或前端在健康检查前退出会立即报告退出码；任一步失败或 Ctrl+C 都进入同一子进程
   清理路径，5 秒内未退出才升级为 kill。
6. fixture 数据库和运行文件只写入 Git 忽略的 `artifacts/demo_stack/`。

## 使用

只读预检：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py --preflight-only
```

默认端口被已有服务占用时，显式选择空闲端口：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py --web-port 5174
```

终端打印 `status=ready` 后访问输出的 `web_url`；按 Ctrl+C 后启动器等待两个子进程退出。
`--run-seconds` 只用于自动冒烟。真实 `local_fallback` 使用方法：

```powershell
& '<Python 3.11 路径>' scripts/run_demo_stack.py `
  --env-file configs/int_m2_full.local.env `
  --case data/cases/case_smoke_001/case.json
```

此路径会先执行既有 env 凭据拒绝、Case/模型路径和 OCR 哈希预检；预检失败时不启动服务。

## 实际验证

- 使用 `--web-port 5174 --run-seconds 1` 真实启动 API 与 Vite。
- `/health` 返回 200、`profile=local_fixture`、数据库正常，前端首页返回 200。
- 自动退出后 18080 和 5174 均无监听进程；未终止已有 5173 Vite。
- Python 启动器/入口定向测试：`33 passed`。
- 项目标准 Python 全仓：`582 passed`；全仓 Ruff 通过。
- 前端：`12 passed`、ESLint 通过、TypeScript/Vite 生产构建通过。
- 新增 Python 文件 Ruff 与 mypy 通过。
