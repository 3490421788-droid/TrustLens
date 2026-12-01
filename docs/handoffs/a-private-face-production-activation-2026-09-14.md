# A：正式 production activation 字节一致性确认

最终本端全仓 891 passed、1 xfailed（新短 basetemp，86.83s）；Ruff check/format、diff check、Git LFS 和库存总账通过。Git暂存blob已实测1812bytes及批准SHA，不仅核对规范化文本。

请基于 B 回传的本次单独正式 activation 完整提交 SHA 确认生产配置；不要以分支最新或 main 代替。授权依据为 A 3c122a35ee07c65970fc5eb50ddf956b9576e360。

生产文件 configs/data/private_face_consumption_approval_v1.json 必须为 **1812 bytes**、UTF-8 无 BOM、LF，原始 SHA-256 **e03d917bd610c4333123850d83727d62ab12aa93b7ebdb6d00410593636732a5**，与前轮已下载私有 proposed_registry.json 逐字节一致。scripts/private_face_consumption_gate.py 的 APPROVAL_SHA256 同值；.gitattributes 强制此生产文件 LF，Git blob 也须同 SHA/大小。

保留 request_sha256=48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928、review_sha=a2a78b3fb3e4610da1d4e18b4604dc13b2bb324f、数据版本 face_restricted_release_candidate_2026-09-14_v1、用途 internal_unlabeled_preparation 及原有精确有序40Case。没有换成本次 proposal 审核 SHA。metric/public=false。除生产配置按明确批准包含原有列表外，不另复制 Case 列表、申请、私有图片或包进 Git。

本轮专项 13 passed；新增测试只读取生产 metadata 并检查原始字节，不 consume。原 pending 拒绝测试改为独立 pending fixture，避免新生产批准被误用来读真实数据；原 owned bytes 测试仍只用合成 fixture。proposal 准备器在已激活状态会拒绝再次准备，旧工具不绕过 pending 前置条件。

请确认上述字节、Git blob、冻结常量、用途/顺序及门禁回归一致。确认前运行流程保持禁止实际消费；未训练、未计算正式指标、未公开分发，正式 Manifest 新增0，五指标 blocked。隐私、许可、train不重审；无需新私有数据 ZIP，沿用已审核 proposal 包。未创建 PR、未合并 main。
