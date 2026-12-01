# 贡献 TrustLens

欢迎贡献可复现的缺陷修复、证据链改进、公开联调样例和文档。改动较大的接口、Schema、模型或数据集时，请先在 Issue 说明使用场景、兼容性及验证方案。涉及安全或隐私的发现请按[安全政策](SECURITY.md)报告。

## 开发环境

- 使用 Git、Python 3.11、Node.js 24 和 pnpm 11.20.0。样例图像随源码提供，按[快速上手](README.md#快速上手)安装 CPU 环境。
- Python 类型检查需要识别可选 OCR/人脸适配器的导入。可在开发虚拟环境按 [CI 配置](.github/workflows/ci.yml)使用 `python -m pip install --no-deps paddleocr==3.7.0 mediapipe==0.10.35`。实际模型环境见[环境与依赖要求](docs/环境与依赖要求.md)。

## 本地检查

在仓库根目录执行以下命令。

```powershell
python -m ruff check src services scripts tests
python -m mypy src services
python -m pytest tests scripts/server_dataset_pack/test_build.py -q -ra
```

Claim60 的六项历史训练复验读取赛事开发时指定版本的 Git 对象。公开源码从首个发布提交开始，缺少这些对象时测试明确跳过对应复验。

在 `web/` 执行前端检查。

```powershell
pnpm install --frozen-lockfile
pnpm test
pnpm lint
pnpm build
```

## 分支与 PR

1. 从最新 `main` 创建 `fix/<topic>`、`feat/<topic>` 或 `docs/<topic>`。每个 PR 聚焦一个可验证目标，关联相关 Issue。
2. 说明变更原因、运行档位影响、验证命令与结果。接口或数据改动需同步相应文档、Schema 及生成物。涉及模型或样例时说明来源、版本和许可。
3. 检查待提交文件与 Markdown 相对链接。发布分支由维护者运行 `python scripts/audit_repository_release.py --expected-branch main`。完整流程见[发布清单](docs/open-source-release-checklist.md)。

## 可以提交的材料

提交空值或占位符示例配置、模型引用与锁文件，以及明确可再分发的合成测试数据。严禁提交实际使用的 `.env`、`.env.*` 或 `*.local.env`、API Key、令牌、密码、私密路径、模型权重、私有真实数据和运行产物。公开模板如 `.env.example` 和 `*.example.env` 中的凭据字段应留空。[模型清单](MODEL_MANIFEST.md) · [数据卡](DATA_CARD.md)

贡献到本项目的原创成果适用 [Apache-2.0](LICENSE)。第三方素材须保留原许可，并说明其是否允许再分发。
