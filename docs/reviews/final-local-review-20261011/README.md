# 2026-10-11 本地终审与仓库整合

后续P2已闭环：[发布链接目标跟踪性修复](p2-tracked-link-closure.md)。原strict xfail改为正常测试，专项11项通过；本页的1 xfail及旧计数保留为当时终审快照，最终main提交和完整CI见最新交付回执。

最新闭环：11项历史mypy错误已逐项处理，67个源文件检查通过；Ruff在保持413条启用规则、仅登记冻结文件TRY203例外的仓库配置下通过。最新全量1272 passed、1 xfailed、11 subtests passed。见[静态检查闭环](static-check-closure.md)和[闭环原始证据](closure-evidence/manifest.json)。下表保留首轮结果及修复过程，不能把首轮FAIL当最终状态。

后续仓库整理与 GitHub CI 已执行，见[恢复备份、分支取舍和 CI 续审](repository-ci-followup.md)。远端 CPU CI 为1270通过/2 CUDA跳过/1 xfail/11子测试通过；前端21通过、lint/build通过。与本地含CUDA合成测试的1272通过分开统计。看板旧全文已归档，当前入口为[项目执行看板](../../项目执行看板.md)。

结论：本地交互与已整合代码的功能回归通过；不是正式比赛发布、真实模型泛化或服务器验收通过。当前有效代码由主线身份校验修复、数据静态访问收紧、消费型 UI、独立数据读写工具和 Claim60 最小运行依赖组成。原始共享工作树及其他人的未提交成果没有被覆盖。

## 检查与缺陷闭环

| 严重性 | 定位、复现及影响 | 处理与本轮证据 |
|---|---|---|
| P1 | 原 `services/api/app.py` 将数据目录整体挂载。仅用合成文件请求 `/dataset/.upload-probe/payload/private.txt`、内部事务文件与未声明成员可得到200，可能暴露同目录内部文件。没有用真实私密内容验证，也没有证实实际泄露。 | `0eb9e3286988ee0d9a9ddac5ce02782838e98825` 引入 `services/api/dataset_files.py`：只允许合法Case及声明且哈希匹配的图片；拒绝隐藏、越界、链接/reparse、非图片及未声明内容。专项50项通过；后续8项边界测试通过，覆盖GET/HEAD、篡改、Case身份、编码穿越/双编码/反斜杠/ADS及真实合成Windows目录链接。部署环境未核验。 |
| P2 | `web/src/pages/AnalysisPage.tsx` 已完成的fixture或未启用模块仍显示等待，容易把没有运行的模型理解为尚在运行。 | `5ba229491fe59244fc6937f0570ebc6f1dfdafe7` 显示“固定演示／未运行模型”及“未执行／本轮未启用”。最终前端21项通过；浏览器核对Case→Run→Report、证据展开、1440/390宽度无横溢，截图明确fixture风险分数不是造假概率。 |
| P2 | 全量Claim60历史分支同时带入58行活动清单、旧准入链与缺失私有Case依赖，不能仅凭无文本冲突合并。 | 试整合 `89876d3c52743f3ad8414e2e458b0d94d66677b3`：3431 passed / 63 failed / 1 xfailed / 11 subtests；普通revert `e69c16013ae25d8f4e95a5aea7aa9640a1905ea8` 撤销，保留回滚引用。63失败包括旧manifest绑定/私有Case前提及更早metadata拒绝码差异，未放宽安全合同。 |
| P2 | 训练入口单独复制会缺失其公开Python依赖；完整源码ZIP也没有历史Git对象。 | 两次窄恢复测试均112 passed / 14 failed / 2 errors，定位缺失导入；随后按精确依赖闭包恢复原字节，`02e4a8bc975b28829f5d0c1fe0f7754b248c5216` 的128项全部通过。入口仍需要完整Git历史，不能宣称仅ZIP可复现真实训练。 |
| P3 | Windows默认GBK解码脚本子进程输出出现原基线warning。 | `0bdaa5447d6e63f9a829929163d8c9529ab5b3fe` 显式UTF-8，最终全量无该warning。 |
| P3 首轮问题已闭环 | `mypy src services` 在 replay.py、ppocr.py、model_rag.py、qwen_review.py、claim_rag.py 共11错误，包含延迟加载对象类型、集合变体、OCR字典类型与缺失stubs。 | 这5个文件与 `98effd279e3eaacb1be344434e4f5a1f2dd49b81` 无diff；首轮记FAIL，随后以精确类型逐项修复并回归；不使用全局忽略。详见静态检查闭环。 |
| P3 已知例外 | `scripts/diagnose_claim_type_model_state.py:291` 原有TRY203；文件被冻结哈希绑定。 | 不改冻结字节。首轮完整Ruff FAIL；后续将该单文件TRY203例外写入ruff.toml并证明413条启用规则未减少，最终按仓库配置PASS。新增异步测试阻塞调用告警已改成 `asyncio.to_thread`，8项复验通过。 |

## 本轮验证

环境：Windows；Python3.11.15、pytest9.1.1；Node24.15.0（项目验证版本24.18.0，launcher记录patch drift）；前端依赖按冻结lock离线安装。`pip check` 无破损依赖。没有安装/更换模型、长训或新建云服务。

| 命令/范围 | 结果 | 日志（相对本轮证据目录） |
|---|---|---|
| `python -m pytest tests scripts/server_dataset_pack/test_build.py -q` | PASS：1270 passed、1 xfailed、11 subtests，165.74s | final-pytest.log |
| `python -m pytest tests/api/test_dataset_files.py -q` | PASS：最终8项，0 skip | security-boundaries-r1.log |
| `python -m pytest tests/claim60_launch tests/test_claim_type_60_label_use_core_v1.py -q` | PASS：128项，合成/Tiny模型；非真实长训 | training-narrow-r2.log |
| `pnpm install --offline --frozen-lockfile` / `pnpm test -- --run` | PASS：21项 | final-web-install.log / final-web-test.log |
| `pnpm lint` / `pnpm build` | PASS | final-web-lint.log / final-web-build.log |
| `python scripts/run_demo_stack.py --api-port 18381 --web-port 15374 --run-seconds 3` | PASS：API health200、Vite ready、local_fixture；监督器结束自有进程 | final-stack-startup.log |
| `python -m ruff check services src scripts tests` | FAIL：冻结文件TRY203保留 | final-ruff-r1.log |
| 上述Ruff加 `--extend-per-file-ignores scripts/diagnose_claim_type_model_state.py:TRY203` | PASS；精确例外，不作为完整lint通过 | final-ruff-frozen-exception.log |
| `python -m mypy src services` | FAIL：11 errors / 5 files | final-mypy.log |
| 数据消费者/七包/图像解码 | PASS于限定完整性范围；见数据审计 | data-validation-r1.json / data-archive-audit.json / image-audit.json |
| 真实模型全链路、真实Claim60CPU/GPU再训、服务器/Linux/异机断网、长训/泛化/自动续训 | NOT_RUN | 不复用历史PASS冒充本轮结果 |
| GitHub CI | 首轮未配置；续审已配置并真实运行，两作业成功。最终提交仍以其自身回执为准 | [CI 续审与固定运行链接](repository-ci-followup.md) |

初始沙箱内pytest无进展已停止，不计通过。首次UI新增断言与旧标题不一致，20 passed / 1 failed；修正测试预期后21 passed。首次数据审计脚本字段假设和消费者`--output`参数调用失败，原始失败日志保留，修正后的成功日志另存。测试中没有把新日志冒充原日志。

## 整合与保留

固定现有远程：`https://github.com/3490421788-droid/competition-of-loreal.git`，私有；默认main。既有集成分支 `integration/INT-M2-UNIFIED` 原SHA `303a3fe184eb4f03f63b12c47e52e280a690ce53`，本轮先快进纳入main `98effd279e3eaacb1be344434e4f5a1f2dd49b81` 的Report/Run/Case身份校验。未创建新远程、未force push、未改权限/保护规则、未删除分支或工作树。

| 来源/批次 | 决策 |
|---|---|
| `origin/main` | 纳入身份一致性修复，专项8项及基线1107项通过。 |
| `codex/server-dataset-tools-handoff-2026-10-09` | 纳入独立相对路径读取器，专项48项与11 subtests通过。 |
| `codex/a-demo-closure-20260928` 经本轮UI修复分支 | 合并 `b0ba2f908ff5b7a64f74abf64943b60f8d0e7090`；冲突看板保留双方全部非标记原文，旧状态明确归档。 |
| `codex/claim60-training-cpu-gpu-final-handoff-20261009` | 全历史批次失败后revert；仅恢复25个运行/依赖/测试/配置文件及LF约束。历史祖先可达不代表全部文件被接受。 |
| `codex/server-dataset-pack-retry-handoff-20261010` | 合并 `20b40726ff6fb173fa6a6d7d6dd6389892473b36`，14个打包/整包核验/交接文件；未重新带入旧活动数据清单。 |
| `codex/a-server-dataset-pack-review-20261011` | 独立审核证据保留原分支 `daf33b52c6b9824d6f02c22e907e6bd381bc1946`；报告读取核对，未将其历史代码再次纳入。 |
| 其他历史准入、状态机/冻结/诊断/实验与独立克隆分支 | 保留。不同冻结依赖、过时数据基线、其他工作树未提交成果或未做最终组合验证，不能安全宣称全部可合并。逐ref SHA/祖先关系/原集成独有提交数见CSV。 |

盘点20个Git公共目录、91个工作树条目、2544个本地/远程跟踪ref条目（跨克隆重复计数）；主仓远端实际heads337（开始时），open PR为0。独立克隆远程跟踪ref只是本地快照，未假装逐个远端更新。原8个脏工作树保留，本轮盘点时第9个脏树为自己的整合树。原主共享树的8项未提交改动保留；其已检出本地INT-M2引用仍停在原SHA，避免移动引用造成用户改动与索引错位。最新可运行工作树是 `<WORKSPACE>/final-review-20261011`；远端集成分支更新后以发布回执为准。

本地保留 `review/FAILED-CLAIM60-FULL-INTEGRATION-20261011` 指向失败整合commit，普通revert仍在最终历史中。没有把失败分支改写成通过或不可恢复删除。审核原始日志可能包含本机路径，留在 `<WORKSPACE>/temp/final-review-20261011/`；仓库仅登记相对路径、哈希和摘要，不声称该目录已上传供异机下载。

## 运行与剩余门槛

在完整Git检出根运行 `python scripts/run_demo_stack.py --preflight-only`，通过后 `python scripts/run_demo_stack.py` 启动固定演示。真实本地模型需按现有运行说明配置受限模型与案例，不能把fixture结果当模型效果。Claim60只读 `python -m scripts.claim60_launch --plan`；隔离合成 `python -m scripts.claim60_launch --synthetic --output "<NEW_SYNTHETIC_OUTPUT>"`，输出目录必须不存在。`PublicGit`还需要固定历史对象；冻结绝对路径安全合同不允许为跨机直接改写。正式源码ZIP的训练复现路径尚未闭合。

提交前必须补齐独立可信真值与指标、真实标准档和服务器冷启动、异机断网演示、现有PPT草稿的当前版本复验、成片与计时彩排、最终ZIP复验。开源模型锁与本地适配器是实现基础；本轮没有以闭源服务替代。当前风险为规则分数，不能宣称校准概率。新许可/来源真实性、近重复人工复核与未取得的后续B原始流均不冒充已审。

本轮尝试读取天池官方532496页面失败，未验证最新截止日期/入口/公开限制。既有私有远程整合不等于公开作品或正式提交。当前执行可确认本地PowerShell命令生效；工具不能独立证明Astra6/高思考设置或本地窗口归属，不作未经核实的模型声明。

配套：[数据审计](data-audit.md)、[逐分支清单](branch-inventory.csv)、[工作树清单](worktree-inventory.json)、[本轮原始日志索引](evidence-index.json)。最终本地/远端完整SHA、CI结果及发布审计在推送后写入本地发布回执，并在交付消息中给出，避免报告自引用提交SHA。

补充材料状态：项目记忆已有2026-10-02产品12页/技术15页PPT与Canva编辑记录。本轮查到两份源PPT（9,656,897 / 9,671,744字节），ZIP CRC通过；这不代表本轮完成视觉逐页审核、线上Canva回读、视频成片或计时彩排。不能沿用旧看板将PPT草稿判定为不存在。
