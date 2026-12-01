# 盲测协议校验器 P1 失败关闭整改

A `4017c3ce34bdc0f65e45f1b856fa97b3b34796b5` 已fetch并完整归档。v3数据/标签PASS，来源许可PASS_WITH_RESTRICTIONS，具体数据用途APPROVED_RESTRICTED；实际训练仍NOT_AUTHORIZED。唯一产品P1是旧校验器仅检查少量顶层字段，A六类篡改全部误放行。

新校验器将现有protocol/request定义为精确合同：根必须object，键集合完全相等，且每项Python类型和值/列表顺序逐项相等。因此状态、标签枚举、最小样本数、角色、五项冻结字段、五步释放序列、两项释放条件、私有保管、五项禁用用途、notes等不能删改重排或扩张，bool不能由int替代。

在精确合同前递归遍历所有mapping/sequence，识别text/content/label/answer/answer_key/label_distribution/template_recipe/generation_recipe/blind text等材料键；仅根`canonical_labels`例外。发现即抛`BLIND_MATERIAL_EXPOSED_TO_DEVELOPER`。成功返回的material/answer flags由空扫描结果计算，training_authorized始终false。未知顶层/嵌套、缺字段和类型漂移均失败。

专项由3扩到11 passed，覆盖A六探针、未知嵌套、缺合同、数组内answer key及正向配置。全仓902 passed/1 xfailed（短basetemp，82.62s），Ruff check/format、diff check、Git LFS、库存总账574引用/567原始SHA及摘要write/check通过。盲测内容、答案、分布、配方仍不存在；集合AWAITING，commitment=null。v3私有字节和协议/request字节未改，不重新上传私有数据。未训练/指标/新增Manifest，不扩大人脸或其他数据用途。
