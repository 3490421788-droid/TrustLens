// 品牌文案与视觉资源集中维护；品牌图不参与核验或报告数据。
export const brand = {
  name: "TrustLens",
  description: "美妆内容可信度核验",
  promise: "让每一次相信，都有依据。",
  splash: {
    title: ["发现肌肤", "的光"],
    description: "看清美妆内容中的图像、宣称与评价，让每一次选择更有依据。",
    action: "点击任意位置进入探索",
    english: "Beauty, in clarity.",
  },
  home: {
    title: ["美，值得", "认真相信。"],
    description: "从一张效果图、一句功效宣称，到一片好评。用可追溯的证据，了解美妆内容里值得相信的部分。",
    primaryAction: "开始内容核验",
    reportAction: "查看我的报告",
    imageCaption: "清透的光，细腻的质地。",
  },
  images: {
    portrait: "/brand/beauty-editorial.webp",
    homeVisual: "/brand/home-still-life-v2.webp",
    texture: "/brand/cream-editorial.webp",
  },
} as const;

export const SPLASH_SEEN_KEY = "trustlens:explored:v1";

export function hasExplored() {
  try { return sessionStorage.getItem(SPLASH_SEEN_KEY) === "yes"; }
  catch { return false; }
}

export function markExplored() {
  try { sessionStorage.setItem(SPLASH_SEEN_KEY, "yes"); }
  catch { /* 禁用存储时仍可正常进入首页。 */ }
}
