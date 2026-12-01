import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes, Link } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { PageTransitions } from "./PageTransitions";

const callbacks: Array<() => void> = [];
const skips: Array<ReturnType<typeof vi.fn>> = [];
function enableSnapshots() {
  callbacks.length = 0; skips.length = 0;
  const start = vi.fn((update: () => void) => {
    callbacks.push(update);
    const skip = vi.fn(); skips.push(skip);
    return { skipTransition: skip, ready: Promise.resolve(), updateCallbackDone: new Promise(() => {}), finished: new Promise(() => {}) };
  });
  Object.defineProperty(document, "startViewTransition", { value: start, configurable: true });
  return start;
}
function mount() {
  render(<MemoryRouter initialEntries={["/first"]}><PageTransitions>{(location) => <Routes location={location}><Route path="*" element={<><h1>{location.pathname}{location.hash}</h1><input aria-label="保留输入" defaultValue="" /><Link to="/second">下一页</Link><Link to="/third">第三页</Link><Link to="/first#section">页内定位</Link></>} /></Routes>}</PageTransitions></MemoryRouter>);
}
afterEach(() => { Reflect.deleteProperty(document, "startViewTransition"); Reflect.deleteProperty(HTMLElement.prototype, "animate"); vi.unstubAllGlobals(); delete document.documentElement.dataset.routeMotion; });

it("keeps the old screen until its snapshot is taken, then opens the destination", async () => {
  const start = enableSnapshots(); mount();
  await userEvent.click(screen.getByRole("link", { name: "下一页" }));
  expect(start).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("heading", { name: "/first" })).toBeInTheDocument();
  await act(async () => callbacks[0]());
  expect(screen.getByRole("heading", { name: "/second" })).toBeInTheDocument();
});
it("skips an interrupted transition and never opens its stale destination", async () => {
  enableSnapshots(); mount();
  await userEvent.click(screen.getByRole("link", { name: "下一页" }));
  await userEvent.click(screen.getByRole("link", { name: "第三页" }));
  expect(skips[0]).toHaveBeenCalled();
  await act(async () => callbacks[0]());
  expect(screen.getByRole("heading", { name: "/first" })).toBeInTheDocument();
  await act(async () => callbacks[1]());
  expect(screen.getByRole("heading", { name: "/third" })).toBeInTheDocument();
});
it("leaves hash navigation and in-progress inputs intact without a page transition", async () => {
  const start = enableSnapshots(); mount();
  await userEvent.type(screen.getByRole("textbox", { name: "保留输入" }), "未提交材料");
  await userEvent.click(screen.getByRole("link", { name: "页内定位" }));
  await screen.findByRole("heading", { name: "/first#section" });
  expect(screen.getByRole("textbox")).toHaveValue("未提交材料");
  expect(start).not.toHaveBeenCalled();
});
it("honors reduced motion even when native transitions are available", async () => {
  const start = enableSnapshots();
  vi.stubGlobal("matchMedia", () => ({ matches: true })); mount();
  await userEvent.click(screen.getByRole("link", { name: "下一页" }));
  await screen.findByRole("heading", { name: "/second" });
  expect(start).not.toHaveBeenCalled();
});
it("continues navigation if the browser cannot start a snapshot", async () => {
  Object.defineProperty(document, "startViewTransition", { value: () => { throw new Error("snapshot unavailable"); }, configurable: true });
  mount(); await userEvent.click(screen.getByRole("link", { name: "下一页" }));
  await waitFor(() => expect(screen.getByRole("heading", { name: "/second" })).toBeInTheDocument());
});
it("crossfades an inert old screen without remounting its live controls when snapshots are unsupported", async () => {
  const finish: Array<() => void> = [];
  const animate = vi.fn(() => ({ cancel: vi.fn(), finished: new Promise<void>((resolve) => finish.push(resolve)) }));
  Object.defineProperty(HTMLElement.prototype, "animate", { value: animate, configurable: true });
  mount();
  await userEvent.type(screen.getByRole("textbox", { name: "保留输入" }), "正在填写");
  await userEvent.click(screen.getByRole("link", { name: "下一页" }));
  await screen.findByRole("heading", { name: "/second" });
  const ghost = document.querySelector<HTMLElement>(".route-ghost");
  expect(ghost).toHaveAttribute("aria-hidden", "true");
  expect(ghost?.inert).toBe(true);
  expect(ghost?.querySelector<HTMLInputElement>("input")?.value).toBe("正在填写");
  expect(screen.getAllByRole("textbox")).toHaveLength(1);
  expect(animate).toHaveBeenCalledTimes(2);
  await act(async () => finish.forEach((resolve) => resolve()));
  expect(document.querySelector(".route-ghost")).toBeNull();
});
