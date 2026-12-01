# A-KB-01 真实来源冻结记录

> 日期：2026-08-09（Asia/Shanghai）
> 分支：`a/A-KB-RAG-01`
> 状态：DONE

## 当前成果

- 已用 10 份真实监管资料替换全部开发占位快照；
- 来源等级：7 份 `official_primary/T1`，3 份 `official_mirror/T2`；
- 已取得并核验 10 个原始 HTML/DOC/DOCX 文件；
- 已保存并核验 9 个来源页面字节；《化妆品标签管理办法》原发页的脚本访问返回 HTTP 412，但已补存人工浏览器页面截图，截图可见 NMPA 域名、索引号 `FGWJ-2021-10001`、标题、发布日期、正文和附件链接；
- 用户已于 2026-08-09 逐份确认 10 份资料当前有效性；依据赛事规则，正式提交前仍需再次核对后续修订、网站声明和许可边界；
- 原始资料保存在本机 `data/kb/raw/`，该目录因许可和再分发边界排除 Git；
- 10 个标准化 Markdown 均从真实原件生成，重跑标准化后哈希 `10/10` 一致；
- 每条来源登记页面哈希、原件哈希、标准化哈希、路径、大小、来源类型、证据等级、原发机构、许可和有效性备注；
- 索引由 10 个来源生成 123 个约 800 字的确定性 Chunk，测试不会再修改正式索引文件；
- 已生成不进入 Git 的确定性团队私有原始证据包，收录 17 个原始文件/页面证据，并以逐文件清单、清单哈希和 ZIP 外部哈希闭合跨机校验链。

## 标签页面独立证据

```text
路径：docs/evidence/a-kb-01/cn-cos-label-2021-77-page.png
大小：316185 bytes
SHA-256：002d4640ef2097124e5675f69455ba6628b17dd96a06efc84b57a2e5e2663213
来源：https://www.nmpa.gov.cn/xxgk/fgwj/xzhgfxwj/20210603171933181.html
```

## 复现入口

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/fetch_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/verify_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/normalize_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/verify_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/build_kb.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts/package_kb_raw.py
```

Word 标准化依赖 Windows Microsoft Word COM；网页正文提取仅使用 Python 标准库。标签管理办法原始 DOCX 因原发页面 HTTP 412 不能自动下载，新电脑需要从团队私有资料盘取得并按冻结哈希验证。

私有包只用于团队跨机复现，不进入 Git、Git LFS、PR、比赛公开源码包或公开交付包。比赛运行包只保留可提交的标准化 Markdown、来源/Chunk 索引与复现脚本；私有云盘链接和密码不得写入仓库。

## 验证结果

```text
normalization_reproducible=10/10
sources=10 source_pages=9 raw_verified=10
sources=10 chunks=123
KB + Claim 专项：17 passed
Python 全仓重跑：308 passed
Ruff check：PASS
Ruff format --check：PASS
私有包文件：17
私有包确定性重建：PASS
私有包 SHA-256：b0b3390cb0434fe3607de33158fa776a54ee2adbe29846eb3402d655a3e852af
```

本轮直接从仓库根目录收集测试时，被既有 `scratch/pytest-*` 权限目录阻断；未删除这些历史目录。限定正式 `tests/` 目录后全仓 `308 passed`，不构成本轮回归。

## 独立复验与关闭

- B 审查分支：`b/B-REVIEW-A-KB-RAG-01`；
- B 审查提交：`59ced62e527afa6690cb937c45a18eb90f1a8b47`；
- 结论：`PASS_WITH_NOTES`，满足关闭条件；
- 第二台电脑验证 ZIP、Manifest、17/17 载荷、10 个 raw、10/10 标准化、123 Chunk 和两次确定性重打包均通过；
- B 备注的 Windows JSONL CRLF 已通过 `newline="\n"` 和字节级回归关闭；
- B 备注的 Word 自动化安全已通过“标准化前 raw 哈希预检 + `AutomationSecurity=3` 强制禁用宏”关闭；
- `A-KB-01` 更新为 `DONE`；`A-RAG-01` 仍为 `DOING`，本结论不包含 BGE-M3、reranker、Qwen 或模型降级测试。

未创建 PR，未合并 `main`。
