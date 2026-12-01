# 操作层级：完整代码与样式

2026-10-13 用户确认的 CTA 视觉参数。组件仍在原 HomePage 中实现，没有新增重复按钮组件，文案和路径不变。主要按钮及透明次要操作的基础样式同时应用于既有同类控件；不改页面背景、摄影或内容模块。

## 1. 完整组件代码

来源：`web/src/pages/HomePage.tsx`，以下为本轮完成时的完整快照。

```tsx
import { ArrowRight, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";

import { BrandVisual } from "../components/BrandVisual";
import { ModelFoundation } from "../components/ModelFoundation";
import { RecentReportPreview } from "../components/RecentReportPreview";
import { brand } from "../content/brand";

export function HomePage() {
  return (
    <div className="brand-home">
      <section className="editorial-hero" aria-labelledby="home-title">
        <div className="editorial-hero-copy">
          <h1 id="home-title">{brand.home.title.map((line) => <span key={line}>{line}</span>)}</h1>
          <p>{brand.home.description}</p>
          <div className="hero-actions">
            <Link className="button primary" to="/analyze">
              {brand.home.primaryAction}<ArrowRight size={18} strokeWidth={1.5} aria-hidden="true" />
            </Link>
            <div className="hero-actions-secondary">
              <Link className="text-link" to="/reports">
                {brand.home.reportAction}<ArrowUpRight size={17} strokeWidth={1.4} aria-hidden="true" />
              </Link>
              <Link className="text-link" to="/examples">
                体验演示案例<ArrowUpRight size={17} strokeWidth={1.4} aria-hidden="true" />
              </Link>
            </div>
          </div>
          <ModelFoundation />
        </div>
        <figure className="editorial-hero-photo"><BrandVisual src={brand.images.homeVisual} alt="透光玻璃、水滴与乳白质地的静物构图。AI 生成品牌视觉，非核验素材或商品推荐。" priority /><figcaption><span>{brand.home.imageCaption}</span><small>AI 生成品牌视觉</small></figcaption></figure>
      </section>

      <div className="brand-principles"><span>图片与文字，一起看。</span><span>每个判断，回到依据。</span><span>不确定，也认真说明。</span></div>

      <RecentReportPreview />

      <section className="editorial-feature" aria-labelledby="comparison-story-title">
        <figure className="editorial-source-photo"><img src="/fixtures/baseline.png" alt="项目已有的合成美妆案例原图，不是用户照片。" width={1024} height={1536} loading="lazy" /><figcaption>项目合成样例 · 非用户照片</figcaption></figure>
        <div className="editorial-feature-copy"><h2 id="comparison-story-title">看见变化，<br />也看清依据。</h2><p>一张前后对比图，可能受光照、角度和修图影响。把图片、原文与评论放在一起，才更容易理解一条内容说了什么，又遗漏了什么。</p><Link className="text-link" to="/examples">从一个具体案例开始<ArrowUpRight size={18} /></Link></div>
      </section>

      <section className="editorial-science" aria-labelledby="science-story-title">
        <div className="editorial-science-copy"><h2 id="science-story-title">科学的判断，<br />也懂得留白。</h2><p>以 Qwen3.5-9B 为主模型路线，结合检索、图像取证与评论分析组织证据。证据不足时，保留疑问；有依据时，让你看得见依据。</p><Link className="text-link" to="/method">了解开源模型与方法<ArrowUpRight size={18} /></Link><span>9B 产品接入待完成；实际参与模型，以本次执行记录为准。</span></div>
        <figure><BrandVisual src={brand.images.texture} alt="奶油质地与柔和自然光的 AI 生成品牌静物视觉，没有商品或功效含义。" /><figcaption>AI 生成材质视觉 · 非商品推荐</figcaption></figure>
      </section>

      <section className="editorial-close"><h2>让选择，多一份清晰。</h2><p>从一条美妆内容开始，看见证据，理解边界。</p><Link className="button primary" to="/analyze">开始内容核验<ArrowRight size={18} /></Link></section>
    </div>
  );
}
```

## 2. 相关 CSS

三个新颜色变量在 `web/src/tokens.css`。下列规则来自 `web/src/brand.css`，复用原字体、3px圆角、180ms与缓动变量；接在原有共用样式后。

```css
:root {
  --cta-surface: #d9a29b;
  --cta-hover: #c88e86;
  --cta-ink: #342724;
}

:focus-visible { outline: 2px solid var(--rose-deep); outline-offset: 5px; }
.text-link, .text-button { font-size: 15px; font-weight: 400; color: var(--ink); }
.text-link { gap: 10px; background: transparent; padding-block: 6px; text-decoration-line: underline; text-decoration-thickness: 1px; text-decoration-color: transparent; text-underline-offset: 6px; transition: color var(--motion-fast) var(--ease), text-decoration-color var(--motion-fast) var(--ease); }
.text-link:hover, .text-link:focus-visible { color: var(--rose-deep); text-decoration-color: currentColor; }
.text-link svg { flex-shrink: 0; stroke-width: 1.4; }
.text-link svg, .header-action svg { transition: transform var(--motion-fast) var(--ease); }
.text-link:hover svg, .header-action:hover svg { transform: translate(2px, -2px); }
.button { min-height: 50px; max-width: 100%; padding: 13px 22px; border-radius: var(--radius); font-size: 15px; font-weight: 400; gap: 12px; text-decoration: none; box-shadow: none; background-image: none; transition: background-color var(--motion-fast), color var(--motion-fast), transform var(--motion-fast); }
.button svg { flex-shrink: 0; stroke-width: 1.5; }
.button.primary { background: var(--cta-surface); color: var(--cta-ink); }
.button.primary:hover:not(:disabled) { background: var(--cta-hover); color: var(--cta-ink); }
.button.primary .button-spinner { border-color: rgb(52 39 36 / 25%); border-top-color: var(--cta-ink); }
.button.secondary { background: transparent; color: var(--cocoa); }
.button.secondary:hover:not(:disabled) { background: transparent; color: var(--rose-deep); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 6px; }
.button:active:not(:disabled) { transform: translateY(1px); }
button:disabled { opacity: .58; cursor: not-allowed; }
.hero-actions { display: flex; align-items: center; gap: 22px; flex-wrap: nowrap; margin-bottom: 0; }
.hero-actions > .button { flex-shrink: 0; white-space: nowrap; }
.hero-actions-secondary { display: flex; align-items: center; gap: 22px; min-width: 0; }
.hero-actions .text-link { min-height: 44px; white-space: nowrap; gap: 8px; }

@media (max-width: 1180px) {
  .hero-actions, .hero-actions-secondary { gap: 16px; }
  .hero-actions .button { padding-inline: 18px; font-size: 14px; }
  .hero-actions .text-link { font-size: 14px; }
}

@media (max-width: 1000px) {
  .hero-actions { flex-direction: column; align-items: stretch; gap: 12px; }
  .hero-actions > .button { width: 100%; }
  .hero-actions-secondary { flex-wrap: wrap; gap: 6px 22px; }
}

@media (max-width: 680px) {
  .hero-actions { gap: 10px; }
  .hero-actions-secondary { flex-direction: column; align-items: flex-start; gap: 2px; }
  .hero-actions .button { padding-inline: 20px; font-size: 15px; }
  .hero-actions .text-link { font-size: 14px; gap: 8px; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

## 3. SVG 箭头

没有新增 SVG 文件，继续使用已有 `lucide-react`：主 CTA 的 `ArrowRight` 为18px、线宽1.5，次要链接的 `ArrowUpRight` 为17px、线宽1.4。组件完整代码已包含调用；图标使用 currentColor，aria-hidden=true，不改变操作的可访问名称。

## 4. 参数与验收

- 主 CTA：#D9A29B → hover #C88E86，文字 #342724；3px圆角，无渐变、无阴影、不放大。
- 次要链接：透明背景，深棕文字；hover颜色变暖，1px下划线渐显，箭头只向右上移动2px。
- 桌面：同一区域横排、垂直居中、不换行；窄屏主按钮独占一行，手机下方链接纵排并保持44px触控区域。
- 功能：/analyze、/reports、/examples 和文案保持不变。
- 检查：桌面1440px与1024px、手机390px和320px验证布局；Lint、生产构建和现有功能测试用于回归。本次截图在 `scratch/cta-hierarchy-20261013/`。
