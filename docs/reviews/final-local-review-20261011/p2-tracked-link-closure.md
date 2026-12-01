# P2：发布链接目标必须进入 Git（2026-10-11 闭环）

## 缺陷与影响

`src/demo/repository_audit.py` 的 `_find_broken_markdown_links` 原先仅对仓库内链接调用 `resolved.exists()`。例如已跟踪 `docs/index.md` 指向 `ignored-evidence.md`，后者在本机存在但没有进入 Git，链接检查仍返回空列表。若目标还被 `.gitignore` 忽略，`git status --porcelain --untracked-files=all` 也为空，外层工作树干净检查无法兜底。接收者干净检出后缺少证据文件；这是发布审计的假阴性，不是 Agent 推理、模型或数据标签缺陷。

问题早于本次整合：原 `main@98effd279e3eaacb1be344434e4f5a1f2dd49b81` 已包含同一实现和探针；`0903a6da`（2026-09-12）把 `test_markdown_link_must_target_a_tracked_file` 标为 strict xfail，理由是当时整改范围外。本轮此前沿用该范围界定过窄；没有冻结哈希或产品决策阻止修复。不能因为严重性为 P2 就永久跳过。

本次 main 合并与分支归档没有引入此缺陷，也没有发现因此形成的当前断链。修复前已逐项检查当前 226 个本地 Markdown 链接，目标均受 Git 跟踪；337 个历史分支身份由固定 SHA 标签保留。历史 handoff 的旧分支命令应按归档说明复现，不能等同 Markdown 链接检查。

## 修复与兼容边界

- 目标文件必须存在且属于 `git ls-files` 集合；目录必须存在且包含被跟踪的后代文件，因为 Git 不保存空目录。
- 同时检查规范化的原始路径、解析链接后的路径及经过的父目录，避免未跟踪别名恰好指向受跟踪文件而被错误接受。父目录检查还防止 Windows 提前折叠 `alias/..`，掩盖干净 Linux 检出缺少该中间目录的问题。
- 继续拒绝仓库外目标和缺失目标；保留有效目录、仓库根目录、相对路径、URL 编码、锚点、外部网址和代码片段的现有处理。此检查不验证远端网址、网页锚点存在性或全文引用语义。
- 移除旧探针的 xfail，不删除断言、不放宽门禁、不修改冻结训练合同或数据清单。归档标签、本地工作树和用户未提交成果均不变。

## 实际回归与 CI

修复前：`python -m pytest tests/unit/demo/test_a_int_m2_review_probes.py::test_markdown_link_must_target_a_tracked_file --runxfail -q`，**1 failed**，实际得到 `[]` 而预期报告未跟踪目标。原日志为本地证据目录的 `p2-before.log`，不是修复后伪造的复现。

最终修复后：`python -m pytest tests/unit/demo/test_repository_audit.py tests/unit/demo/test_a_int_m2_review_probes.py -q -ra`，**11 passed**，0 skip、0 xfail。新增用例覆盖仅含未跟踪内容/空目录、缺失但仍在索引的文件、正确目录及编码路径；另建真实临时 Git 仓库，用被忽略文件证明整个工作树可保持干净但链接仍会拒绝。两个真实目录链接测试覆盖未跟踪别名和链接父目录越界。

中间版本的 9 项用例曾通过；补充目录链接测试后发现 Windows 路径折叠问题，随后父目录检查又暴露根目录链接误拒，两轮均为 1 failed / 10 passed。这些中间失败日志保留；修正后最终 11 项通过。未用中间版本全量结果冒充最终代码验收。

既有 GitHub workflow 一直会运行该探针，但此前把预期失败接受为 xfail，并不代表漏洞修复。移除标记后，它随完整 `pytest tests scripts/server_dataset_pack/test_build.py -q -ra` 运行，失败将直接使 CI 失败。最终完整测试、main SHA、远端读回及精确 SHA 的 CI 终态写入最终交付回执；旧提交测试计数与 xfail 记录保留为历史，不改写成当时已通过。

本地最终完整回归：**1277 passed、11 subtests passed，134.75秒，0 skip、0 xfail**；完整Ruff通过、Mypy全部67源文件通过。最终代码对830个跟踪路径执行修复后的Markdown链接及私有材料边界检查，0问题。推送后的CI仍须检查其自身精确SHA，不能以该本地结果替代远端结论。
