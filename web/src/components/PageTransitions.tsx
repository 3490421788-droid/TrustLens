import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { flushSync } from "react-dom";
import { useLocation, type Location } from "react-router-dom";

// 在旧页面快照完成后才提交新路由，覆盖 Link、按钮导航及浏览器前进/后退。
export function PageTransitions({ children }: { children: (location: Location) => ReactNode }) {
  const destination = useLocation();
  const [shown, setShown] = useState(destination);
  const committed = useRef(destination);
  const scene = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (committed.current === destination) return;
    const previous = committed.current;
    let cancelled = false;
    let transition: ViewTransition | undefined;
    let ghost: HTMLDivElement | undefined;
    const animations: Animation[] = [];
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
    const changedPage = previous.pathname !== destination.pathname || previous.search !== destination.search;
    const native = changedPage && !reduced && typeof document.startViewTransition === "function";
    const duration = previous.pathname === "/splash" || previous.pathname === "/" ? 720 : 460;
    function crossfade() {
      if (!scene.current?.animate) return;
      // 惰性 DOM 副本保留离开画面，不挂载另一份 React 页面或重新执行请求。
      const copy = scene.current.cloneNode(true) as HTMLDivElement;
      const sourceFields = scene.current.querySelectorAll<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>("input,textarea,select");
      const copiedFields = copy.querySelectorAll<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>("input,textarea,select");
      sourceFields.forEach((field, index) => { if (!(field instanceof HTMLInputElement && field.type === "file")) copiedFields[index].value = field.value; });
      copy.querySelectorAll("[id]").forEach((node) => node.removeAttribute("id"));
      copy.style.transform = `translateY(${-window.scrollY}px)`;
      copy.style.width = `${scene.current.getBoundingClientRect().width}px`;
      // sticky/fixed 导航在副本中固定到离开时的屏幕位置。
      for (const selector of [".topbar", ".mobile-nav", ".report-reading-nav"]) {
        const source = scene.current.querySelector<HTMLElement>(selector);
        const target = copy.querySelector<HTMLElement>(selector);
        if (source && target && ["sticky", "fixed"].includes(getComputedStyle(source).position)) {
          const rect = source.getBoundingClientRect();
          Object.assign(target.style, { position: "absolute", top: `${rect.top + window.scrollY}px`, left: `${rect.left}px`, width: `${rect.width}px`, bottom: "auto", margin: "0" });
        }
      }
      ghost = document.createElement("div"); ghost.className = "route-ghost";
      ghost.setAttribute("aria-hidden", "true"); ghost.inert = true;
      ghost.append(copy); document.body.append(ghost);
    }
    if (changedPage && !reduced && !native) crossfade();
    const commit = () => {
      if (cancelled) return;
      committed.current = destination;
      flushSync(() => setShown(destination));
      // 没有原生快照能力时，旧画面与新页面交叠淡化；hash 不重播。
      if (changedPage && !reduced && !native && scene.current?.animate) {
        animations.push(scene.current.animate([{ opacity: 0, transform: "translateY(8px)" }, { opacity: 1, transform: "none" }], { duration, easing: "cubic-bezier(.16,1,.3,1)" }));
        if (ghost) animations.push(ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: duration / 2, easing: "ease-out", fill: "forwards" }));
        void Promise.all(animations.map((animation) => animation.finished.catch(() => {}))).then(() => ghost?.remove());
      }
    };
    if (native) {
      const kind = previous.pathname === "/splash" || previous.pathname === "/" ? "splash" : "page";
      document.documentElement.dataset.routeMotion = kind;
      try {
        transition = document.startViewTransition(commit);
        // 被快速连续导航中断是正常情形；失败时也不能阻挡真实路由。
        void transition.ready.catch(() => {});
        void transition.updateCallbackDone.catch(() => { if (!cancelled) commit(); });
        void transition.finished.catch(() => {}).then(() => { if (!cancelled) delete document.documentElement.dataset.routeMotion; });
      } catch { queueMicrotask(commit); }
    } else queueMicrotask(commit);
    return () => {
      cancelled = true;
      transition?.skipTransition();
      animations.forEach((animation) => animation.cancel()); ghost?.remove();
      if (native) delete document.documentElement.dataset.routeMotion;
    };
  }, [destination]);

  return <div className="route-scene" ref={scene}>{children(shown)}</div>;
}
