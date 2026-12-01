import {
  Activity,
  ArchiveRestore,
  ArrowLeft,
  FileSearch,
  FlaskConical,
  ScanEye,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { getHealth } from "../api/client";
import { runtimeLabels } from "./modelCatalog";
import { brand, markExplored } from "../content/brand";

const navItems = [
  { to: "/home", label: "品牌首页", icon: ScanEye, end: true },
  { to: "/analyze", label: "内容核验", icon: FileSearch, end: false },
  { to: "/reports", label: "报告档案", icon: ArchiveRestore, end: false },
  { to: "/method", label: "开源与方法", icon: FlaskConical, end: false },
];

export function AppShell() {
  const [profile, setProfile] = useState("checking");
  const location = useLocation();

  useEffect(() => {
    if (location.pathname === "/home") markExplored();
    // 页内锚点由浏览器负责；重复聚焦 main 会打断其滚动与键盘定位。
    if (location.hash) return;
    window.scrollTo({ top: 0, behavior: "instant" });
    document.getElementById("main-content")?.focus({ preventScroll: true });
  }, [location.pathname, location.hash]);

  useEffect(() => {
    let disposed = false;
    getHealth()
      .then((health) => { if (!disposed) setProfile(health.profile); })
      .catch(() => { if (!disposed) setProfile("unavailable"); });
    return () => { disposed = true; };
  }, []);

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">跳到页面内容</a>
      <header className={location.pathname === "/home" ? "topbar home-topbar" : "topbar"}>
        <div className="header-brand-group">
          {location.pathname === "/home" && (
            <Link className="home-splash-back" to="/splash" aria-label="返回开屏页" title="返回开屏页">
              <ArrowLeft size={20} strokeWidth={1.5} aria-hidden="true" />
            </Link>
          )}
          <NavLink className="brand" to="/home" aria-label="TrustLens 首页">
            <span>
              <strong>{brand.name}</strong>
              <small>美妆内容 · 有据可依</small>
            </span>
          </NavLink>
        </div>
        <nav className="topnav" aria-label="主导航">
          {navItems.map(({ to, label, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => isActive || (to === "/reports" && location.pathname.startsWith("/replays")) || (to === "/analyze" && (location.pathname.startsWith("/analysis/") || location.pathname === "/examples")) ? "topnav-item active" : "topnav-item"}>
              {label}
            </NavLink>
          ))}
        </nav>
        <Link className="header-action" to="/analyze">开始核验 <FileSearch size={16} /></Link>
      </header>
      <main className="main-content" id="main-content" tabIndex={-1}>
        <Outlet />
      </main>
      <nav className="mobile-nav" aria-label="移动端主导航">
        {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => isActive || (to === "/analyze" && location.pathname === "/examples") ? "nav-item active" : "nav-item"}
            >
              <Icon size={18} />
              <span>{label}</span>
            </NavLink>
        ))}
      </nav>
      <footer className="site-footer"><div className="footer-signature"><span className="footer-brand">{brand.name}</span><p>{brand.promise}</p><small>{brand.description}</small></div><nav aria-label="页脚导航"><NavLink to="/home">首页</NavLink><NavLink to="/analyze">内容核验</NavLink><NavLink to="/reports">报告档案</NavLink><NavLink to="/method">开源与方法</NavLink></nav><div className="footer-note"><span className="runtime-pill" title={`当前 API 运行档：${profile}`} aria-label={`当前 API 运行档：${profile}`}><Activity size={14} />{runtimeLabels[profile] ?? profile}</span><small>判断有依据，也有适用边界。</small></div></footer>
    </div>
  );
}
