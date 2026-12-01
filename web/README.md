# TrustLens 品牌与核验前端

## 2026-10-18：报告先让普通用户读懂

报告默认按“结论含义 → 已查到的线索 → 对应材料 → 各项解释 → 下一步行动”阅读。配图文字读取会解释识别数量与不确定之处；单图不做前后比较、没有提交评论与执行失败分别说明。风险数值、模型名称、Evidence 编号、原始局限和报告 JSON 移到可展开的技术记录，API 原始字段不变。“证据不足”不再在封面和档案中显示容易被误解的 0/100。

`components/reportPresentation.ts` 只映射已知生产者和结构化状态，不调用其他模型润色、不补写检测发现。unknown 不改成图文一致，读取到文字不改成功效已证实。未识别的方法仍保留原始发现。已完成 73 项前端测试、Lint、构建和 1440px / 390px 阅读检查；本次只读取已有报告，不触发推理。详见[报告阅读说明](../docs/design/report-readable-20261018.md)。

2026-10-13 在 `ui/beauty-trust-experience` 分支升级已有 Web，并按用户授权保存到 GitHub 分支 `codex/ui-beauty-trust-experience`，基础为 `main@e52cbdda2b20ad513df891f2b2c758f368bb8cc0`。继续使用 React、TypeScript、Vite、React Router 和原 API；该轮没有新增框架、动画库，也未修改后端、模型、训练、Case / Evidence / Report 合同或既有照片。2026-10-15 的接口补齐范围见文末。

## 启动

按根 README 启动 API。仅验证界面时，使用隔离 local_fixture，不启动真实模型：

```powershell
$env:TRUSTLENS_RUNTIME_PROFILE = 'local_fixture'
$env:TRUSTLENS_DATABASE_URL = 'sqlite+aiosqlite:///./scratch/ui-preview/ui-preview.db'
& '/path/to/miniforge3/envs/trustlens-a-py311/python.exe' -m uvicorn services.api.app:app --host 127.0.0.1 --port 18080
```

在 web 目录执行：

```powershell
pnpm.cmd dev --host 127.0.0.1
```

默认代理到 127.0.0.1:18080；可通过既有 TRUSTLENS_API_TARGET 配置改变。访问 http://127.0.0.1:5173/。

## 页面与兼容流程

| 路由 | 内容 |
| --- | --- |
| / | 首次会话显示品牌开屏；进入后同会话返回根入口到首页 |
| /splash | 可随时再次查看开屏 |
| /home | 品牌首页、核验与报告入口、实际最近报告、案例与开源专题 |
| /analyze | 用户材料入口：选择单图或前后图、填写帖子原文、粘贴或导入评论并提交核验 |
| /examples | 原有 CasePage：合成示例或原有实时档预置内容与开始核验 |
| /analysis/:runId | 原有 Run 状态、错误、降级和模块台账 |
| /reports | 本浏览器最近核验记录，以及原有历史案例入口 |
| /reports/:runId | 原有实时报告深层路由，可直接访问和刷新 |
| /replays、/replays/:runId | 原有历史冻结包与只读报告，不触发推理 |
| /method | 既有开源模型、官方来源、运行与评测边界 |

入口流程为开屏 → 首页 → 用户材料提交（或独立演示案例）→ 分析状态 → 核验报告；首页也可直接进入报告档案。深层链接不经过开屏。原图与证据、详细核验和建议均提供真实页内导航，详情使用原生 details / summary。

开屏现在以英文大标题和中文小标题呈现，入口改为屏幕下方中央的呼吸小字“点击任意位置进入探索”。背景点击或键盘激活提示均进入首页；开源方法链接独立可用。全站路由通过 `PageTransitions` 交接旧/新画面（开屏720ms、日常460ms），覆盖链接、程序导航和前进后退。支持原生 View Transitions，也为旧浏览器提供惰性 DOM 副本淡化；页内锚点不播放，减少动态效果时直接导航。53项测试、Lint与构建通过，包含过渡中断、降级清理和键盘/链接路径。

## 提交自己的材料

材料入口支持单图和前后图两种模式，均需填写非空帖子原文。单图只提交一份原文件（role=image），不复制成前后图；前后图模式需要两张图片，可加最多 4 张补充图片。支持 JPG、PNG、WebP，每张最多 50 MB、图片总量最多 150 MB。浏览器计算原始文件 SHA-256，保留字节，用系统生成的安全文件名调用既有 `POST /api/cases/upload`，再调用分析接口。服务还会校验实际格式、像素数量与隐私元数据；前端不会自动压缩或删除元数据。

评论可逐行粘贴（每行一条），或导入 UTF-8 CSV，最多 200 条、每条最多 2000 字。CSV 表头为 `text,timestamp,rating,account`，后三项可空；时间示例 `2026-10-13 10:30`，无时区时按北京时间处理，评分范围 0—5。账号标识经平台名参与 SHA-256 后上传，原标识不进入 Case。缺失时间、评分和账号保持 null，不制造元数据。CSV 导入成功后替代粘贴内容，表单提供空白模板和导入预览。

“阅读重点”和“特别想核对的地方”与证据输入分开，仅在 sessionStorage 保存并绑定本次 Case / Run；报告提供已有证据的阅读入口或缺少证据说明。它们不会改变执行范围或判断，也不是任意问题自动问答。上传成功后的核验重试复用已保存 Case；上传响应中断造成重复编号时，需重新核对已有 Case 的图文、评论和身份后才会继续。

当前本机 `local_fixture` 可以走完真实上传流程，但报告仍为固定接口演示。真实模型结果需要后端配置就绪后在实际执行记录中确认。local_fallback 下单图仅跳过不适用的 Face 前后几何比较；启用 cross_modal 且输入/运行环境有效时继续执行，保留 OCR 和已配置的独立模块。真正 Face 失败的双图流程仍阻断其下游跨模态。跳过不产生证据，也不代表检测成功或低风险。纯文本、仅评论入口和自由问答仍未开放。用户上传目录 `data/cases/user_*/` 已加入 Git 忽略规则，上传材料不会自动进入数据集清单或训练。

实现范围与验收记录见 [用户材料入口](../docs/design/user-input-entry-20261013.md)。

报告档案只在 localStorage 保存最近 12 个运行编号，不缓存或伪造报告内容。结论、风险指数和时间从原 getReport / getRun API 获取；无法读取时保留编号并提供重试。项目未提供全局用户报告列表 API，因此这不是跨设备账户档案；已有预跑历史仍按原 API 读取。

## 组件与设计系统

- `content/brand.ts`：可替换品牌文案与视觉路径，会话级开屏状态。
- `pages/SplashScreen.tsx`、`HomePage.tsx`、`ReportArchivePage.tsx`：新增页面。
- `components/BrandVisual.tsx`、`RecentReportPreview.tsx`、`ReportCover.tsx`：品牌图片、真实报告预览与核心结论。
- `data/reportHistory.ts`：运行编号索引与真实 API 读取。
- `components/AppShell.tsx`：统一导航、返回、焦点与 Footer。
- `tokens.css`：颜色、字体、间距、容器、按钮圆角与动效的集中变量。
- `brand.css`：品牌入口、杂志式页面构图与业务页统一样式。
- 原 `EvidenceExplorer`、`ImageComparison`、`RunLedger`、报告建议和证据字段继续复用。

设计方向见 [产品说明](../PRODUCT.md)、[页面设计约束](../docs/design/trustlens-ui-experience.md) 和 [设计系统](../DESIGN.md)。图片与字体来源、完整生成提示词见 [ASSET_SOURCES.md](public/ASSET_SOURCES.md)。AI 生成品牌素材只用于美感表达；原有核验照片和 SHA-256 未改变。

## 数据真实性与证据

并排 / 滑动对比使用原始输入，不表示检测定位或对齐结果。文字高亮采用实际 Evidence 区间并按 Unicode 字符处理；评论只按明确 candidate_signals 高亮，主题簇不是异常证据。历史附件走既有冻结包接口，不混入当前可变案例。实时附件通过 GET /api/runs/{run_id}/artifacts/{evidence_id}/{artifact_id} 读取，只开放本次运行中声明的 artifacts/ 文件；读取时核对 SHA-256、实际内容与媒体类型，单件上限 32 MiB，不开放任意文件路径。图片附件支持加载、失败和重试；技术详情中的路径可打开原始附件。模型响应不等于已确认的篡改区域，坐标空间以原 Evidence 为准。

浏览器验证仅运行隔离 local_fixture。固定演示明确标识，不读取模型权重，不作为检测效果或现场实时八模块能力声明。

## 检查与后续移动端

```powershell
pnpm.cmd test --reporter=dot
pnpm.cmd lint
pnpm.cmd build
```

本轮覆盖开屏与首页、报告空状态、实际运行编号读取、重试、原有分析和冻结报告，以及证据定位边界。浏览器检查 1440px 桌面、1264px 笔记本与 390px 基础窄屏，实际验证入口、提交、报告读取、折叠、滑动对比键盘和锚点，修正旧导航 grid 拉伸、照片高度和页内焦点干扰。

移动端保留基础断点与可用导航，后续需要针对 320–430px 真机、触摸对比分界、浏览器安全区、较长证据和横竖屏做专门验收；本次以桌面为交付重点。

2026-10-13 已接续完成首页无人物静物、边缘羽化与开屏辅助文字去底框的验收。测试、Lint、构建及实际页面流程均通过，具体记录见 [接续验收](../docs/design/20261013-ui-continuation-verification.md)。

模型说明已根据团队 12 页赛事材料的第 6、9 页及 `configs/runtime_profiles.yaml` 核对：Qwen3.5-9B + LoRA 为训练与正式应用主模型路线，Qwen3.5-4B 4bit / NF4 为本地联调与低显存保底。9B 适配器通过显式候选配置接入产品，默认4B路由不变；候选器一次分析预算、固定输入/解码及后续真实验收范围见[单图跨模态合流记录](../docs/implementation_records/single-image-xmodal-integration-20261015.md)。前端介绍与实际 Run / Evidence 分开。记录见 [模型角色修正](../docs/design/model-role-correction-20261013.md)。

2026-10-15 已用新单图入口完成一次真实 9B 微调候选验收；原始录像、证据与 API 启动命令见[有限连续演示说明](../docs/demo/candidate-continuous-demo-20261015.md)。连续演示时由 API 操作人显式配置 `TRUSTLENS_XMODAL_CANDIDATE_ANALYSIS_LIMIT=5`（默认1、范围1–10），逐次等报告完成后再提交；预算耗尽返回明确错误，不自动重启或生成。该配置的新增验证是本地CPU合成测试，真实单次耗时不代表整体性能或准确率。


## 2026-10-15 接口补齐

附件预览、单图入口、Face 合法跳过回放已补齐，最小兼容修复见 [验收记录](../docs/design/artifacts-single-image-20261015.md)。历史快照仍需通过字节哈希、隐私和引用校验；只额外接受没有伪造输出的 Face skipped，以及明确因上游 Face 不可用而跳过的 cross_modal。失败、超时、回退及其他模块 skipped 不作为成功回放。

分析接口仍同步返回最终 Run；真正实时的 Run ID 提前返回与进度轮询本轮暂缓，页面不模拟实时进度。测试和浏览器验收使用合成材料与模型替身，不代表真实模型效果。
