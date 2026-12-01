# 仓库整理记录（2026-08-06）

## 整理范围

本次只整理 `b/B-FACE-01` 分支内由 B 负责的 Adapter、数据、测试、实施记录和本地产物边界。未删除或重写 A 的 Schema、计划、规格、API 目录，也未改动 `main`。

## 已完成整理

1. **分支边界**
   - `main` 保持在 `444f4ac`；
   - A 分支保持在 `17bf173`；
   - B 通过 merge commit `d371661` 在独立分支接入合同；
   - 后续 Adapter 与数据工作集中在 `b/B-FACE-01`。
2. **应用代码**
   - 共享合同保留在 `src/schemas/`；
   - 模型接入集中在 `src/adapters/`；
   - 可执行入口集中在 `scripts/`；
   - 大模型权重继续只存在 `/path/to/trustlens`，不进入仓库。
3. **数据分层**
   - 原始联调素材保留在 `data/source_material/`；
   - 合同完整冒烟案例进入 `data/cases/`；
   - 根 Manifest 与独立复核队列放在 `data/`；
   - Case 图片、掩码和复核联系表统一由 Git LFS 管理。
4. **文档状态**
   - README、数据目录说明、数据卡和任务看板已与实际结果对齐；
   - 2026-08-05 的 B-DATA 就绪文档保留为历史记录，并指向新实施记录；
   - 新增 B-FACE、B-DATA 实施记录和 A 协作清单。
5. **本地产物**
   - `artifacts/` 继续默认忽略，只追踪目录说明；
   - 目录说明列出稳定性报告、Adapter 矩阵、校验报告和提交包的位置；
   - `.env.local`、模型缓存、原始 JSON 报告和 ZIP 未提交；
   - 未执行 `git clean`，因此没有误删本地环境文件或用户数据。
6. **本地记忆防护**
   - `.gitignore` 增加 `PROJECT_MEMORY.local.md`，防止本地项目记忆误入提交；
   - 正式记忆文档保存在仓库外的 `/path/to/workspace`，另行验证。

## 状态校正

- `B-FACE-01`：`REVIEW`，Evidence 1.1 严格迁移及本机真实模型复验完成，等待 A 独立代码复核；
- `B-DATA-00`：`REVIEW`，机器校验完成，等待 A 独立标注复核；
- `B-AIGC-01`：`REVIEW`，CO-SPY/AIDE 本地正式 Evidence 1.1 Adapter、真实权重冒烟、确定性哈希和资源记录完成；服务器档未验收；
- `B-VISION-01`：`REVIEW`，本地正式 IML-ViT Evidence 1.1 Adapter、真实权重冒烟和资源记录完成；服务器标准档仍受 `B-SERVER-01` 阻塞；
- `GATE-LFS`：`BLOCKED`，本机验证完成，等待 A 第二台电脑拉取复验；
- `B-SERVER-01`：继续 `BLOCKED`，尚无服务器账号和真实配置。

## 保留而未清理的本地内容

以下内容均被 Git 忽略且可能仍有复核价值，因此本次只登记、不删除：

- `.env.local`；
- `.pytest_cache/`、`.ruff_cache/`、`.mypy_cache/`；
- `artifacts/model_stability/`；
- `artifacts/submission_smoke_v1/` 和本地 ZIP；
- MediaPipe 单例与 12 Case 矩阵产物；
- `logs/`。

如果后续需要释放空间，应先根据 `artifacts/README.md` 核对实施记录已经保存哈希，再由用户明确确认清理目标。
