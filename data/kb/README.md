# TrustLens 离线知识库快照

本目录是 `A-KB-01` 的离线、可复现知识库。`source_catalog.jsonl` 同时登记来源页面、原始附件、标准化文本的路径、大小和 SHA-256；`snapshots/` 保存可提交的 UTF-8 标准化文本；`sources.jsonl` 与 `chunks.jsonl` 由 `scripts/build_kb.py` 生成。

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\build_kb.py --chunk-chars 800
```

原始 HTML/DOC/DOCX 保存在本机 `data/kb/raw/`，因网站许可和再分发边界尚未冻结，该目录不进入 Git。新电脑需按目录中的哈希从精确 `source_url` 或团队私有资料盘取得原件，然后运行：

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\verify_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\normalize_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\verify_kb_sources.py
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\build_kb.py
```

团队内部跨机分发使用确定性私有证据包，包内包含原始文件、来源页面、独立页面截图、逐文件清单和清单哈希：

```powershell
/path/to/miniforge3/envs/trustlens-a-py311/python.exe scripts\package_kb_raw.py
```

默认输出 `artifacts/trustlens-kb-raw-v1.zip` 和同名 `.sha256`。二者均不进入 Git；云盘链接、密码和第三方原始全文也不得写入仓库。

Word 标准化使用 Windows Microsoft Word COM，在打开原件前完成 raw 大小与哈希预检、强制禁用宏，并以只读方式导出 UTF-8 文本；HTML 使用 Python 标准库从中国政府网页正文容器提取。任何页面、原件或标准化快照的大小/哈希变化都会被拒绝。正式提交前仍需逐页复核现行有效性、后续修订和网站声明。

本阶段只冻结来源和分块合同，不包含向量库、BGE 召回、reranker 或 Qwen 复核；这些属于 `A-RAG-01`。
