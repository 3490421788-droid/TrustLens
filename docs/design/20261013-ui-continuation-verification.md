# 美妆品牌前端接续验收（2026-10-13）

接续对话：设计面向评委的美妆科技前端（`01a132f0-a854-72b3-af60-1a3888602601`）。原对话最后数次中断的错误为 `Selected model is at capacity`；本次从已有文件继续验收，没有重新设计或重复生成图片。

## 最后请求与实现

- 首页主视觉使用 `web/public/brand/home-still-life-v2.webp`：玻璃、水滴与乳白质地，无人物，与开屏人像区分。
- `web/src/brand.css` 通过两个相交的透明度遮罩羽化照片四边；玻璃与质地细节保留，边缘融入象牙白背景。
- 开屏右上产品描述、底部 AI 视觉标识及开源方法入口均无底框、无边框。右上使用浅色文字，底部通过整幅照片连续提亮承托可可棕文字。
- 开屏最小高度已由原对话改为 680px。本次确认 1264 × 712 笔记本视口和 1440 × 900 桌面视口的底部文字可见；布局测量容许 1px 的浮点误差。

上述 UI 代码均已在原对话落盘，本次保留并完成实际验收。

## 本次检查

- `pnpm.cmd test --reporter=dot`：4 个测试文件、27 项测试全部通过。
- `pnpm.cmd lint`：通过。
- `pnpm.cmd build`：TypeScript 与 Vite 生产构建通过。
- `git diff --check`：通过；Git 提示 PRODUCT.md 下次写入索引时可能转换 CRLF，没有空白错误。
- 实际浏览器走通：开屏 → 首页 → 内容核验 → 分析完成 → 核验报告 → 返回首页；报告档案和开源方法入口可访问。
- 新固定演示运行：`run_e21c2308a1b74f1e88ef16139dedccf0`。结论、证据充分度、输入质量、风险指数、证据及建议由原 API 读取，页面明确标识固定演示。
- 报告图像维度可展开、收起；并排切换到滑动对比正常，键盘右方向键将分界值从 50 改为 51。
- 首页显示新运行记录，报告档案保留既有记录。
- 桌面 1440px、笔记本 1264px 与基础窄屏 390px 已实际检查；首页和开屏无横向溢出，主视觉加载正常。390px 首页保留单栏重排及底部导航。
- 检查路径内浏览器没有捕获 error / warn 日志。

截图存于 `.impeccable/review/ui-continuation-20261013/`：`home-desktop.jpg`、`home-mobile.jpg`、`splash-desktop.jpg`、`splash-mobile.jpg`。

## 预览与范围

本机预览：http://127.0.0.1:5173/splash 与 http://127.0.0.1:5173/home。API http://127.0.0.1:18080/health 返回 `status=ok`、`profile=local_fixture`、`database=ok`。

Windows 沙箱内未能看到现有监听端口，初次 pnpm 检查也因现有 node_modules 的 realpath 权限失败；提升权限后检查全部通过。进一步检查确认原预览进程仍在运行，额外启动尝试因端口占用退出，最终复用原服务。`scratch/ui-preview/preview-processes.json` 恢复记录实际监听进程。

验收完成时分支为 `ui/beauty-trust-experience`，改动尚未提交或推送。随后用户授权将此版本推送至 GitHub 新 UI 分支，本次交付分支为 `codex/ui-beauty-trust-experience`，不合并 main。只运行隔离固定演示，没有执行真实模型、训练或效果评测，也没有修改后端合同。移动端真机、触摸与安全区仍属后续验收范围。
