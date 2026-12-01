# 正式 activation：已落盘，待 A 生产字节确认

最终全仓：891 passed、1 xfailed，86.83s，UTF-8 环境、新短 basetemp 从头通过。首次默认临时目录运行停在既有 API 上传阶段，已停止本轮对应测试进程后重跑；不把首次未完成算通过，也不宣称已定位根因。13专项、Ruff check/format、diff check、Git LFS 与总账库存574引用/567原始SHA通过。暂存Git blob和生产工作树均1812bytes/批准原始SHA，与私有proposal逐字节一致。

A 3c122a35ee07c65970fc5eb50ddf956b9576e360 已 fetch 并逐项核对报告/验证日志/空未通过清单，归档入 reviews/a-private-face-activation-2026-09-14。按用户明确授权把 approved registry 原样落入生产，未修改任何字段；代码冻结常量同步 e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5。配置1812bytes、UTF-8/LF，生产位置/工作树/Git blob须逐字节一致。.gitattributes仅新增该文件LF约束。

用途仍internal_unlabeled_preparation，原申请48ea...、前轮review_sha a2a78...、版本/40Case有序集合不变。正式指标与公开分发false。原private proposal、activation receipt、候选receipt和源图不动。生产consumertrue只反映已批准registry落盘，首次真实消费仍需A生产字节确认。没有调用真实consume，没有启动训练、计算正式指标或公开分发；Manifest新增0、五指标blocked。

专项13 passed。历史pending测试使用独立fixture；新生产metadata测试检查原始SHA/1812bytes/LF及全scope，不读取图片。复核清单：../handoffs/a-private-face-production-activation-2026-09-14.md。此轮为单独正式activation提交，不创建PR、不合并main。
