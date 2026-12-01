---
name: TrustLens
description: 美妆内容可信度核验的品牌与证据界面
colors:
  cocoa: "#4e3933"
  cta-surface: "#d9a29b"
  cta-hover: "#c88e86"
  cta-ink: "#342724"
  rose-deep: "#8b514c"
  blush: "#e9b8b1"
  rose: "#c9827c"
  accent-soft: "#f0ded7"
  ivory: "#f7f3ee"
  cream: "#efe7de"
  white: "#ffffff"
  muted: "#74635b"
  line: "#d9cec3"
  red: "#913e37"
  amber: "#7b572b"
typography:
  display:
    fontFamily: "Bodoni Moda, Noto Serif SC, Songti SC, SimSun, serif"
    fontSize: "clamp(52px, 5.3vw, 76px)"
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: "0.01em"
  headline:
    fontFamily: "Bodoni Moda, Noto Serif SC, Songti SC, SimSun, serif"
    fontSize: "clamp(36px, 4vw, 54px)"
    fontWeight: 400
    lineHeight: 1.35
    letterSpacing: "0.025em"
  title:
    fontFamily: "Bodoni Moda, Noto Serif SC, Songti SC, SimSun, serif"
    fontSize: "clamp(26px, 2.6vw, 36px)"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0.025em"
  body:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "16px"
    lineHeight: 1.8
  label:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "13px"
  button:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.8
  link:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.6
  navigation:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
  status:
    fontFamily: "Noto Sans SC, Microsoft YaHei UI, Microsoft YaHei, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 500
    lineHeight: 1.6
  brand:
    fontFamily: "Bodoni Moda, serif"
    fontSize: "35px"
    fontWeight: 400
    lineHeight: 1.15
    letterSpacing: "-0.025em"
  score:
    fontFamily: "Bodoni Moda, serif"
    fontSize: "90px"
    fontWeight: 400
    lineHeight: 1.05
rounded:
  flat: "0"
  radius: "3px"
  tag: "5px"
  selected-evidence: "8px"
spacing:
  gutter: "clamp(24px, 5.55vw, 80px)"
  section-space: "clamp(72px, 7.8vw, 112px)"
components:
  button-primary:
    backgroundColor: "{colors.cta-surface}"
    textColor: "{colors.cta-ink}"
    typography: "{typography.button}"
    rounded: "{rounded.radius}"
    padding: "13px 22px"
  button-primary-hover:
    backgroundColor: "{colors.cta-hover}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.cocoa}"
    typography: "{typography.button}"
    rounded: "{rounded.radius}"
    padding: "13px 22px"
  button-secondary-hover:
    backgroundColor: "transparent"
    textColor: "{colors.rose-deep}"
  button-hero:
    backgroundColor: "{colors.cta-surface}"
    textColor: "{colors.cta-ink}"
    typography: "{typography.button}"
    rounded: "{rounded.radius}"
    padding: "13px 22px"
  button-hero-hover:
    backgroundColor: "{colors.cta-hover}"
    textColor: "{colors.cta-ink}"
  text-link:
    textColor: "{colors.cocoa}"
    typography: "{typography.link}"
    padding: "6px 0"
  navigation-item:
    textColor: "{colors.muted}"
    typography: "{typography.navigation}"
    padding: "10px 0"
  navigation-item-active:
    textColor: "{colors.cocoa}"
  status-tag:
    typography: "{typography.status}"
    rounded: "{rounded.tag}"
    padding: "5px 9px"
  status-tag-neutral:
    backgroundColor: "{colors.cream}"
    textColor: "#60534b"
  status-tag-success:
    backgroundColor: "#e6eee7"
    textColor: "#315b42"
  status-tag-active:
    backgroundColor: "#f5ead6"
    textColor: "#755125"
  status-tag-failed:
    backgroundColor: "#f5e4e0"
    textColor: "{colors.red}"
  page-state:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.muted}"
    rounded: "{rounded.flat}"
    padding: "48px"
  report-risk-panel:
    backgroundColor: "{colors.cream}"
    textColor: "{colors.muted}"
    rounded: "{rounded.flat}"
    padding: "30px 32px"
  comparison-range:
    width: "100%"
  dimension-disclosure:
    textColor: "{colors.cocoa}"
    rounded: "{rounded.flat}"
    padding: "24px 0"
---

# Design System: TrustLens

## Overview

**Creative North Star: "Beauty, in clarity."**

TrustLens 的视觉方向是高级护肤品牌、科学可信度与编辑杂志感。温暖纸色、低饱和玫瑰色、深可可棕和细衬线标题形成品牌气质；大图与留白承载情绪，正文与任务控件保持清晰。业务始终是美妆内容可信度核验，涉及图像、功效宣称、评论和图文关系。

视觉语气冷静、明确、克制。判断、证据充分度、输入质量、证据与行动建议保留各自层级，不通过配色或排版把未知包装成确定。品牌人像与静物是 AI 生成视觉，展示时标明来源；合成案例与报告材料继续保留真实身份和适用边界。

**Key Characteristics:**

- 温暖低饱和的纸色与玫瑰色，深可可棕承担主要文字和行动。
- 自托管衬线品牌与中文标题，系统无衬线正文。
- 大图、留白、细分隔线和平面色层；任务区使用可扫描的内容分组。
- 结论可回到原材料与证据，不确定性与下一步建议始终可见。

本文件从当前实现提取。品牌值以 [tokens.css](web/src/tokens.css) 为权威，具体组件以 [brand.css](web/src/brand.css) 和仍生效的 [consumer.css](web/src/consumer.css) 为准。样式加载顺序是 styles.css → consumer.css → tokens.css → brand.css；frontmatter 记录已使用的核心值，组件例外按实际选择器保留。页面策略见 [体验说明](docs/design/trustlens-ui-experience.md)。

.impeccable/design.json 使用 schemaVersion 2，只扩展色彩元数据、色阶预览、动效、断点与组件片段。色阶按现有颜色的色相和色度生成八档 OKLCH 预览，不是新增的界面配色或已使用的设计 token。

## Colors

整体色感来自象牙纸、奶油材质和柔和玫瑰，较深色值负责文字、焦点和可操作状态。

### Primary

- **深可可棕**（cocoa）：主要正文、导航当前项、通用主按钮与结论标题，提供稳定的视觉重心。
- **深玫瑰**（rose-deep）：主按钮悬停、键盘焦点、文本链接反馈和证据关联提示，延续品牌色而保持辨识度。

### Secondary

- **腮粉**（blush）：编辑式首页的主行动按钮，用于品牌入口中的柔和强调。
- **低饱和玫瑰**（rose）：首页主行动悬停与滚动条。
- **暖粉底色**（accent-soft）：次按钮悬停、案例选择与证据选择状态。

### Tertiary

- **砖红风险色**（red）：失败、错误及风险提示图标。
- **褐金警示色**（amber）：进行中、降级与待核对提示的语义细节。

既有状态标签保留自身的成功绿、警示褐金、失败砖红和相应浅底色；其精确值在 frontmatter 的组件子 token 中，不把状态色扩展成另一套品牌主色。

### Neutral

- **象牙纸**（ivory）：页面、顶部导航和报告阅读导航的背景。
- **奶油纸**（cream）：报告摘要、说明、空状态、建议与品牌静物的平面分组。
- **白色材料面**（white）：主按钮文字与完整证据材料面。
- **暖灰正文**（muted）：说明、元数据、来源与次级文字。
- **暖灰分隔线**（line）：栏目、列表与阅读结构的细边线。

兼容别名继续存在：ink / green-dark 指向 cocoa，surface 指向 white，soft 指向 cream，green 指向 rose-deep。新增样式优先使用其真实品牌或语义名称，frontmatter 不重复登记相同值。

### Named Rules

**The Evidence Color Rule.** 颜色只辅助表达状态。风险、完成、未知和证据不足都必须保留文字；品牌人像的色感不能充当检测结果。

## Typography

**Display Font:** Bodoni Moda、Noto Serif SC，后备为 Songti SC、SimSun、serif。

**Body Font:** Noto Sans SC、Microsoft YaHei UI、Microsoft YaHei、system-ui、sans-serif；正文按系统可用字体回退。

**Label/Mono Font:** 标签使用正文栈；技术编号与哈希使用 Consolas、Cascadia Code、monospace。

**Character:** 英文品牌采用高对比衬线，中文标题以轻盈的宋体笔画形成编辑感；正文和状态保留无衬线的阅读效率。Bodoni Moda 是本地可变 TTF（400–900），Noto Serif SC 是本地标题子集 TTF（400）；两者使用 font-display: swap，没有运行时网络字体依赖。

### Hierarchy

- **Display**：用于编辑式首页主标题，按 frontmatter 的 display 角色缩放。开屏英文主标题采用 Bodoni Moda（clamp(56px, 5.5vw, 80px)，行高 1.15），中文副标题采用宋体栈（30px），不是所有页面的默认字号。
- **Headline**：普通页面一级标题；核验、报告、档案与方法页按各自已实现的局部字号调整。
- **Title**：主要区块标题使用衬线；维度标题与交互列表使用正文栈，避免证据阅读区持续切换字形。
- **Body**：默认正文行高宽松；品牌介绍常用局部行高（1.9），报告说明常用（1.85）。短说明有明确宽度约束，首页介绍最大宽度（375px），报告结论说明最大宽度（530px）。
- **Label / Status**：标签与状态保持紧凑，技术信息按需展开。
- **Brand / Score**：品牌字标与风险数字使用 Bodoni Moda；风险数字采用 lining-nums、tabular-nums，并始终配合“风险指数不等于造假概率”的说明。

### Named Rules

**The Editorial Type Rule.** 中文衬线标题使用现有的 400 字重；不要用合成粗体改变本地标题子集的气质。正文、操作与证据细节使用系统无衬线栈。

## Layout

桌面优先，以最大内容宽度（1280px）和两侧可伸缩 gutter 组织页面。主内容、首页和页脚共用居中容器；顶部导航沿同一对齐逻辑展开。gutter 与 section-space 的权威值在 frontmatter，窄视口（680px 以下）分别覆盖为（22px）与（64px）。

页面主要采用左右双栏、上下章节与完整宽度的分隔线，而非连续的独立卡片。首页图文、核验材料与说明、报告原材料与证据列表各有局部比例；正文区的双栏不要求复制品牌首页的构图。区块留白由 section-space 形成节奏，任务区以更紧的局部间距保持连续阅读。

当前品牌层在（1180px）压缩间距，在（900px）调整导航、栏宽与报告摘要，在（680px）将主要图文和证据工作区改为单栏。宽视口（1600px 以上）调整开屏图像定位与文案起点。既有 consumer.css 中（1080px）与（760px）的规则仍生效；导航在（760px 以下）切换到底部移动导航。新断点不抹去这两组继承规则。

顶部栏默认高度（96px），900px 以下为（82px），680px 以下为（78px）；报告阅读导航按相应顶部高度粘附。已有基础重排不代表完成真机交互或精细移动端验收。

## Elevation & Depth

当前品牌层采用平面分层，不使用浮起投影。奶油色块、象牙背景、白色证据面、细边线和图片错位底板形成深度；顶部导航、历史卡片及完整证据项已明确取消阴影。tokens.css 中预留的 shadow 未被组件引用，因此不作为当前系统的 elevation token 写入 sidecar。

### Named Rules

**The Flat Surface Rule.** 内容面以色层、留白和细线分组；保持现有平面感，不为普通面板增加浮起投影。

## Shapes

内容面、图像、报告列表与原生折叠项以直角为主。通用按钮仅使用小幅柔化的 radius，状态标签使用 tag；当前选中证据条仍沿用 selected-evidence 的圆角，是已存在的状态例外。图片查看工具按钮保留局部小圆角（2px）。原生滑杆及部分小图标保留圆形形态，不把圆形图标容器推广为大面积卡片轮廓。

首页主视觉使用独立的无人物静物摄影，照片四边通过相交的线性透明度遮罩柔和融入象牙背景；只处理画面边界，不模糊玻璃、水滴与乳白质地细节，也不影响业务材料的完整展示。开屏保留人像，辅助文字不加底框：右上采用象牙白字与轻微文字阴影，底部用可可棕字配合整幅照片的柔和提亮。品牌图片与提示词集中维护，不复用为核验输入。

边线主要承担栏目、列表与阅读导航的组织，使用细线（1px）。键盘焦点是深玫瑰实线（2px），向外偏移（5px），与选中填色、边线和悬停状态区分。

## Components

### Buttons

行动克制、清晰，陶土粉实心按钮只承担主要动作，次要操作使用透明背景文字。

- **Shape:** 3px 小圆角，无阴影和渐变；通用按钮最小高度（50px），内部左右内容以（12px）间距排列，SVG 线宽 1.5。
- **Primary / Hero:** cta-surface（#D9A29B）底、cta-ink（#342724）字；padding 使用 frontmatter 的 button-primary。悬停转为 cta-hover（#C88E86），不放大。
- **Secondary:** 透明背景、cocoa 字；悬停转为 rose-deep，并呈现1px下划线。
- **Hero actions:** 桌面主按钮与两个次要链接保持同一横向区域、垂直居中且文案不换行。1000px 以下避免狭窄侧栏拥挤，主按钮独占一行；680px 以下两个文字链接纵向排列，触控区域至少44px。链接以180ms颜色/细下划线反馈、细线箭头向右上移动2px。
- **Hover / Focus:** 按钮背景、文字与位移以 motion-fast（180ms）改变；按下向下移动（1px）。禁用态不透明度（0.58），使用 not-allowed 光标。焦点沿用全局可见轮廓。

### Chips

状态标签是紧凑的说明，配色服务于文本状态。

- **Style:** 小圆角、无额外投影，字重与 padding 由 status-tag 规定。
- **State:** neutral / success / active / failed 直接对应当前状态文本；“证据不足”和“当前不可用”使用明确的中性文字，不能改成完成状态。
- **Filter / Action:** 原材料类型切换和图片查看工具是按钮，使用 aria-pressed 表示选择，不把静态状态标签伪装成可点击筛选器。

### Cards / Containers

容器为阅读和任务分组，形状服从内容。

- **Corner Style:** 主要内容面直角；选中证据条保留已有圆角例外。
- **Background:** cream 用于报告摘要、建议、说明与空状态；完整证据项使用 white。
- **Shadow Strategy:** 采用 Elevation & Depth 的平面规则。
- **Border:** 栏目、列表与阅读导航使用 line 细线；大量品牌区块依靠留白，无完整边框。
- **Internal Padding:** 通知（20px 24px）、通用空状态（48px）、风险摘要（30px 32px）、下一步建议（44px）是现有局部规格，不把这些尺寸虚构成统一未使用的 spacing scale。
- **Unavailable:** 报告和材料读取失败时保留明确说明与重试操作；品牌图加载失败保留奶油占位、TrustLens 字标和“品牌视觉 · 待替换”。

### Inputs / Fields

当前主流程的原生输入是图片对比分界滑杆，没有已实现的自由文本表单样式可提取。

- **Style:** range 宽度铺满容器，上下 margin（12px），accent-color 使用 rose-deep。
- **Focus:** 使用全局可见焦点；原生滑杆支持键盘调节，具有“前后图对比分界”的关联标签。
- **Behavior:** 先并排查看，用户可切换为滑动对比；图片使用 contain 保留材料内容。图片缺失时展示文本占位，比较备注始终说明光照、角度与拍摄条件也影响观感。

### Navigation

顶部导航使用正文栈、小字号和细底线，当前项与悬停项转为主要文字色；当前项底线使用 rose-deep。顶部“开始核验”保留明确入口；页脚提供业务与方法链接。移动导航沿既有 760px 切换规则出现，680px 品牌层继续调整底色与标签。跳到内容链接、语义 nav、当前项和可见焦点持续保留。

报告阅读导航提供核心结论、原图与证据、详细核验、下一步建议四个页内入口；锚点定位考虑粘附的顶部栏。

### Report Cover & Evidence Reading

报告封面先解释原报告的判断及其含义，右侧奶油面承载下一步阅读建议。默认不以风险数字作为大标题，尤其不能把“证据不足”时的 0 分表达为安全；原始数值完整保留在折叠技术详情中。日期来自原 Run，读取不到时间时保持未知。固定演示和历史预跑各有明确身份，不用品牌视觉替代原帖。

证据工作区根据实际证据切换图片、正文或评论；选择证据后展示关联材料与局限。正文高亮表示审阅区间，评论高亮表示生产者定位的可观察信号。图像附件和掩码只能来自对应报告的真实产物，实时附件尚不可展示时保留说明。

四项核验以普通用户的问题命名，采用原生 details / summary。默认状态区分“未提供评论”“单图未做前后对比”与真正未完成的检查；展开后阅读通俗解释和对应证据入口。发现优先呈现图文观察，再说明依据缺口；原始模型文案、证据编号、数值和全部局限仍可从技术详情追溯，不由展示层改写判断。档案仅以本浏览器保存的运行编号建立索引，结果与时间每次由原 API 读取；空状态、无法取回和重试都是真实状态。

开屏人像保留轻微缩放淡入（1.3s），英文大标题置于中文小标题上方。下方屏幕中央以无底框小字提示“点击任意位置进入探索”，3.4s 缓慢呼吸，点击背景或提示均可进入首页；链接保留独立行为，提示可用键盘操作。呼吸在提示离屏、页面隐藏或悬停/聚焦时暂停。

页面切换由统一 PageTransitions 管理：开屏交接为720ms，日常跳转为460ms，旧画面更快退去。优先用浏览器 View Transitions 快照；不支持时用不执行请求的 inert / aria-hidden 旧 DOM 副本交叠淡化。覆盖按钮导航、链接及前进后退；页内锚点不重播，不重挂应用导航。快速连续跳转会取消上一段过渡并进入最后目标。prefers-reduced-motion 禁用呼吸、页面位移和过渡，并取消平滑滚动；业务状态文字保持可读。

## Do's and Don'ts

### Do:

- **Do** 使用 tokens.css 中的品牌变量，并按最终 CSS 覆盖关系保留组件的真实状态。
- **Do** 让衬线标题保持 400 字重，正文、操作和证据细节保持清晰的系统无衬线栈。
- **Do** 在核验材料中使用 contain 保留图片内容，并使原文、评论和附件可追溯。
- **Do** 保留文字状态、可见键盘焦点、原生滑杆和原生折叠语义。
- **Do** 明确标记 AI 生成品牌视觉、合成样例、固定演示和历史预跑身份。
- **Do** 让风险边界、证据不足、局限和下一步建议保持可读。

### Don't:

- **Don't** 将界面改成肌肤诊断、个人肤质评分、护理建议或商品推荐。
- **Don't** 将品牌人像和静物作为用户照片、核验输入、功效证明或模型发现。
- **Don't** 将风险指数、未校准模型分数或演示数值表达为造假概率或正式准确率。
- **Don't** 虚构报告日期、置信度、用户身份、异常区域或历史结果。
- **Don't** 用开屏动画等待或视觉效果阻挡主要业务入口。
- **Don't** 把基础响应式规则写成已经完成真机与全部移动端验收。
