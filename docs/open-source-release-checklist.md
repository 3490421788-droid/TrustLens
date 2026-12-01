# TrustLens 版本发布

## 验证发布提交

- 从干净的 `main` 工作树运行[贡献指南](../CONTRIBUTING.md)里的测试、Lint 和构建。
- 执行 `python scripts/audit_repository_release.py --expected-branch main`，核对提交范围、必要文档、相对链接和文件大小。
- 检查准备公开的 Git 引用和发布附件。源码包只包含可公开的代码、文档及合成演示素材。权重、私有数据、运行记录和登录凭据由各部署方另行管理。
- 核对第三方素材的许可与署名，保留[项目许可证](../LICENSE)和[模型清单](../MODEL_MANIFEST.md)。

## 发布 GitHub 版本

确认准备发布的提交后打版本标签，并在 GitHub Releases 说明运行方法、版本边界及变化。首次版本的合成演示素材随源码提供，直接使用[快速上手](../README.md#快速上手)即可运行。

