# UI 资产来源

- `fonts/bodoni-moda.ttf`：Bodoni Moda 可变正体，2026-10-13 从 Google Fonts 官方仓库 `https://github.com/google/fonts/tree/main/ofl/bodonimoda` 下载；随附 `fonts/OFL-Bodoni-Moda.txt`。只用于 TrustLens 品牌和短英文展示，不安装系统字体，也不依赖运行时网络字体。
- `fixtures/baseline.png`、`fixtures/manipulated.png`：沿用项目既有的内部全合成接口演示照片。文件内容未修改；原身份与 SHA-256 继续使用 `src/fixtures/case.ts` 的记录。两张图都不能作为自然真实图或准确率评测依据。
- `/dataset/<case_id>/...`：沿用已登记 Case 的图片输入，由现有只读数据接口供图，并在页面标识“团队合成”。不从 Canva 复制人物或素材，不新增训练样本。
- `/api/replays/.../artifacts/...`：仅展示历史冻结包中实际存在的证据附件，由原服务逐次校验后读取；不绘制虚构异常区域。
- 图标：项目已有 `lucide-react` 依赖，没有增加图标或动画库。
- `fonts/noto-serif-sc-editorial.ttf`：Noto Serif SC 400 的中文标题子集，2026-10-13 从 Google Fonts CSS API 与官方字体服务下载，原字体来自 [Google Fonts Noto Serif SC](https://github.com/google/fonts/tree/main/ofl/notoserifsc)，随附 `fonts/OFL-Noto-Serif-SC.txt`。实际文件为 TTF，约 43KB。新增文案缺字时回退到系统宋体；需要统一扩展标题字形时更新子集即可。运行时不加载外部字体。
- `brand/beauty-editorial.webp`：使用内置 `image_gen` 生成的虚构成年人物品牌视觉，1536 × 1024。原始生成文件为 `/path/to/user-home/.codex/generated_images/01a132f0-a854-72b3-af60-1a3888602601/exec-3d4aee20-50f1-4a64-88f6-0cfe7b9c7a11.png`。只做 WebP 编码压缩，构图与像素尺寸不变。完整提示词保存于 [beauty-editorial.prompt.txt](brand/beauty-editorial.prompt.txt)，同时写入 WebP EXIF ImageDescription。
- `brand/cream-editorial.webp`：使用内置 `image_gen` 生成的奶油与水质地静物，1536 × 1024。原始文件为同目录的 `exec-43ac14d4-e103-4a51-9fba-c159a298486c.png`。完整提示词保存于 [cream-editorial.prompt.txt](brand/cream-editorial.prompt.txt)，同时写入 WebP EXIF ImageDescription。没有品牌包装或商品，不能作为产品推荐或功效证明。
- `brand/home-still-life-v2.webp`：2026-10-13 按用户“首页不重复人像”的反馈，使用内置 `image_gen` 生成玻璃、水滴与乳白质地的无人物静物，1536 × 1024，约 89KB；仅用于首页主视觉，开屏继续使用原人像。原始文件为同目录的 `exec-20807ce5-4bf6-4953-90d4-c4727facbdc0.png`。只做 WebP 编码压缩，完整提示词保存于 [home-still-life-v2.prompt.txt](brand/home-still-life-v2.prompt.txt)，同时写入 WebP EXIF ImageDescription。边界融合由页面 CSS 完成，素材中没有商品、人物或功效结论。

品牌图片均已本地化，只在品牌开屏与首页使用，界面明示 AI 生成。它们没有进入 Case、模型输入、报告证据或测试样本目录。原有 `fixtures` PNG 和既有数据集完全保留。

截图是本地验收记录，不作为产品里的检测证据。
