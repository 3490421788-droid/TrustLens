# 私有人脸合同动态身份与精确成员整改

A 定向报告 `355351e7a72a6c80ae1da8b03ed1b2c72695f592`：原静态两 P1 和 UTF-8/LF P2 已关闭，新增 TOCTOU 与额外载荷两 P1。当前为本端修复、待 A 独立复验，不自动 PASS。

## 验证边界

- `DatasetSnapshot.capture` 枚举文件和目录，拒绝链接、Windows reparse、硬链接、特殊文件及大小写重复；读取前后比较 lstat/fstat 身份，再复枚举。数据保存为只读映射中的不可变 bytes，不使用临时可变磁盘快照。
- 源 Case 先绑定仓库独立 SHA，再确定性重建 Case/图片路径允许集合；精确比较所有文件及其必要目录，额外空目录也拒绝。真实集合为 3 个 metadata、40 个冻结源 JSON、40 个 canonical JSON、96 图，共 179 文件。
- 锚点、Case/Manifest schema、完整 Manifest、哈希、图片发布隐私/格式检查及完整像素解码，全部读取同一 owned bytes。移除标准校验/发布审计对原目录的再次语义读取；冻结合同明确无 mask/span/comment label，全部 train 同组，故保持这些标准约束。
- 成功前重新闭合所有目录/文件身份、逐字节比对，再次枚举。文字交接工具直接使用验证器返回的同一快照，不在验证后重读 governance/Case 重新形成信任边界。
- 成功只证明此冻结快照及最终检查点；不承诺返回后可变目录永不变化。后续消费必须使用该快照或重新校验，不能把本次成功当作任意未来路径读取的许可。

## 验证与数据边界

首轮新动态/额外门禁 16 场景及旧专项共 35 passed；随后补缺失与相同字节替换身份回归，共 20 新测试。全仓 864 passed、1 xfailed、1 warning；warning 为既有 Windows GBK help 子进程读取，xfail 为延期 Markdown P2。Ruff 与 Git LFS 通过。

真实私有 prepared v3 独立重跑 40 Case/96 图/31 人物组通过，warnings 0。原文件与独立锚点不改，隐私、许可和 train split 的 A 批准不重审，全部 indeterminate/weak，正式 Manifest 新增 0，不训练、不创建 PR、不合并 main。

## A 完整物理复跑补图

A 报告指出仅持有 78/96 个冻结图片哈希。补充 real_012/016/018/019/021/022/023/024/025 各两张既有批准派生图，不补原始敏感 EXIF 图、不重做输出。

补包由验证返回的同一 owned bytes 构建，18 图 + index + receipt，20 ZIP 成员，CRC 和成员逐字节比对通过。ZIP 96,490,584 bytes，SHA-256 `b8131a04d55de4d67553cafe1bb7dff819612a50c7c649fd6b21f6fc5267d2d2`。分为六片（前五片各 16,777,216 bytes，最后 12,604,504 bytes），独立 parts 清单记录每片 SHA；上传状态另见最终交接记录。

最终六片、1,488 bytes 哈希清单、1,097 bytes 重组脚本均上传成功，并逐项回读文件名、大小、父目录。上传前未发现同名补包，未改共享权限。重组脚本本机实际重组并通过 ZIP 总 SHA。私有载荷未进入 Git/LFS。

已有文字 v2 包字节不变，继续复用（SHA `56f40b00a28d066cc78616c3dfa5a80d3b1187ad63b62123d35d84e460b03fa4`）。重建 prepared_text 时只加入图片的 cases 相对路径，不把 image_index/补包 receipt 放入受管数据根，否则新精确成员门禁应拒绝。
