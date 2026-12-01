import { ArrowUpRight } from "lucide-react";
import { useEffect, useRef, type MouseEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { BrandVisual } from "../components/BrandVisual";
import { brand, hasExplored, markExplored } from "../content/brand";

export function EntryPage() {
  return hasExplored() ? <Navigate to="/home" replace /> : <SplashScreen />;
}

export function SplashScreen() {
  const navigate = useNavigate();
  const entering = useRef(false);
  const cue = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    // 先准备首页主图，让开屏交接时有完整画面。
    const image = new Image(); image.src = brand.images.homeVisual;
    let visible = true;
    const update = () => { if (cue.current) cue.current.dataset.paused = String(document.hidden || !visible); };
    const observer = typeof IntersectionObserver === "function" ? new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; update(); }) : null;
    if (cue.current) observer?.observe(cue.current);
    document.addEventListener("visibilitychange", update); update();
    return () => { observer?.disconnect(); document.removeEventListener("visibilitychange", update); };
  }, []);
  function enter() { if (entering.current) return; entering.current = true; markExplored(); navigate("/home", { replace: true }); }
  function enterFromBackground(event: MouseEvent<HTMLElement>) {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.altKey || event.shiftKey || (event.target as HTMLElement).closest("a,button") || window.getSelection()?.toString()) return;
    enter();
  }
  return (
    <main className="splash-page" id="main-content" onClick={enterFromBackground}>
      <BrandVisual src={brand.images.portrait} alt="柔和自然光下的虚构成年人物，保留自然肌肤纹理。AI 生成品牌视觉。" className="splash-visual" priority />
      <header className="splash-header"><Link to="/home" onClick={markExplored} className="splash-brand" aria-label="TrustLens 首页">{brand.name}</Link><span>{brand.description}</span></header>
      <section className="splash-copy" aria-labelledby="splash-title">
        <h1 id="splash-title" lang="en">{brand.splash.english}</h1>
        <p className="splash-chinese">{brand.splash.title.join("")}</p>
        <p className="splash-description">{brand.splash.description}</p>
      </section>
      <button type="button" className="splash-enter" onClick={enter}><span ref={cue}>{brand.splash.action}</span></button>
      <footer className="splash-footer"><span>{brand.promise}</span><small>AI 生成品牌视觉 · 非用户照片</small><Link to="/method">基于开源大模型<ArrowUpRight size={15} /></Link></footer>
    </main>
  );
}
