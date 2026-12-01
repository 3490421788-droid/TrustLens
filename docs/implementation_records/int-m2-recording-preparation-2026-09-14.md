# 演示录屏材料独立准备

按正式数据优先队列暂停不解锁验收的工具追加，本轮推进交付材料预备，不做训练、指标、服务器或延期P2。新增三分钟内部录屏分镜、口播、镜头证据与停止条件、双视口/隐私/计时/独立成片验收及回填字段，README和执行看板同步。

核对既有四分钟runbook、A最终INT-DEMO报告、只读回放实现记录及README入口。只使用既有synthetic smoke和已审真实模型预跑快照，禁止私有人脸40Case/京东/隔离小红书等受限素材。预跑/现场/fixture明确分段，不把排序分作概率、不把unknown作normal、不填未完成的效果指标。旧脚本“当前正式数据12条smoke”更正为“Manifest登记12条smoke，不是正式效果金标准”。

验证：validate_offline_presets.py为4/4 passed，图片引用哈希全部匹配；run_demo_stack.py --preflight-only为passed/errors空，Python3.11.15/Node24.15.0/pnpm11.20.0；提示NODE_PATCH_DRIFT（历史validated24.18.0），未升级或改环境。此预检replay=disabled，不是预跑包重新审计；未启动服务、模型或推理。git diff check通过，文件链接与既有入口核对。

分镜准备完成不表示视频已录制或三分钟计时通过，也不把INT-DEMO历史工程PASS当本稿独立验收；A-MATERIAL-01仍TODO。实际录屏前需要确认视频保存位置，按既有流程启用/审计真实回放并进行本次桌面与390px检查，录制后再交A成片审核。公开/赛事提交前另核素材公开权限及最新官方要求。本轮没有公开、提交、上传新私有包、创建PR或合并main。
