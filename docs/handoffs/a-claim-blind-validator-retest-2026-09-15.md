# A：宣称类型盲测 validator P1 定向复验

审核依据：A `4017c3ce34bdc0f65e45f1b856fa97b3b34796b5` 对产品 `1fdbbed51165392cf41ec9a215dcba433129c089` 的报告。本轮只整改 `scripts/validate_claim_blind_protocol.py` 及负向测试，归档A报告并同步状态；v3私有文件、生成器、数据内容/标签/许可/用途、协议与请求字节均不改。请以B最终回传的新完整提交SHA为唯一产品基线。

请运行正例和独立负向探针，至少覆盖：

1. `payload.text/payload.labels`及更深数组/对象嵌套；
2. 顶层或嵌套`template_recipe`、`generation_recipe`、`answer_key`、blind text、label distribution别名；
3. input release改成立即释放，或answer release条件漂移；
4. 清空、删字段、重排或替换5项pre-evaluation freeze合同；
5. 清空、删字段、重排或替换5步release sequence；
6. 从五项forbidden uses中删除training/threshold/hyperparameter/early_stopping/prompt_revision任一项；
7. protocol/request任意顶层未知字段、嵌套未知对象、缺字段、类型漂移（特别是bool/int混淆）、canonical labels/status/count/roles/custody/notes漂移。

实现先递归扫描材料键，再做精确schema。唯一允许的标签字段是根级`canonical_labels`；扫描无发现且完整合同逐项相等后才返回passed。`blind_material_present`来自实际扫描结果，不是未检查即固定声明；成功时应false，发现材料时必须抛错且不返回passed。专项11 passed；全仓902 passed/1 xfailed（短basetemp，82.62s），Ruff check/format、diff check、Git LFS、库存总账和摘要write/check通过。

本轮不得创建或回传盲测正文、答案、标签分布或配方。集合状态仍`AWAITING_NON_DEVELOPER_BLIND_SET`，commitment为null。请仅回validator裁决；非训练成员后续私建盲测并只返回不可逆集合ID/哈希承诺。v3数据用途限批不等于实际开训，训练仍disabled；模型资产/许可、runner、恢复失败合同、两样本冒烟和执行activation不在本次工具复验范围。未训练、未指标、未新增正式Manifest、未建PR/未合并main。
