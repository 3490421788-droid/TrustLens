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
