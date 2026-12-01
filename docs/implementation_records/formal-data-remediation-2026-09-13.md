# 四域正式数据整改进展（2026-09-13）

依据A冻结提交 `f28b77bf906d702534b59fdd4d2b6ac6ed8a73c0`，详见[A结果接收](a-formal-admission-received-2026-09-13.md)。只整改候选，不覆盖原包、不补造许可/标签，不改main、生产阈值或启动训练。

## 本轮完成：合成工程整改

- P1-ADM-02：制包器新增 `candidate_manifest_DRAFT.jsonl`，22条Case路径及7个mask引用与实际 `cases/` 载荷闭合。历史Manifest原字节保留追溯，不作为有效输入。新投影标签indeterminate，评论确定性标签清空，group及待审许可继承；train仅统一占位，split_frozen=false，不是训练授权。
- P1-ADM-03：逐例匹配已知制作模板，去除显式全合成/操纵标签和制作免责声明，保留宣传主张或克制描述；去掉场景中的fictional adult制作声明。不认识的模板拒绝发布。22例已生成去提示正文候选，原Case哈希与新Case哈希均登记。
- 本包历史元数据、sample_id、REVIEW、图像角色和评论尚须独立全字段泄漏审查；不是安全盲测输入入口，不宣称P1-ADM-03已获A关闭。掩码保持Evidence，GroundTruth全部draft/weak/indeterminate。
- 两项实际CLI验证：数据22Case/29图/7mask，0errors/0warnings；GroundTruth上下文passed、批准0、正式gold/评论/像素指标输入0。

## ZIP上传成功

- 路径：`/path/to/workspace/private_intake/synthetic_formal_material_review_2026-09-13_v3.zip`
- 50,785,655bytes；137成员；SHA-256 `6400380636131b346a9f9ee8ee60c84dcc222a34f3b0803d901664e3ad28101a`。
- 比赛数据内v3整改包（私有分享链接已移除），Drive ID `1nmJs88jRqfKriCbYZd9avKMhAxn0AoQY`。
- 上传前同名搜索空、本地SHA复算一致；上传success=true，回读文件名/ZIP MIME/大小及比赛数据父目录一致。未修改权限，未宣称远端SHA已独立复算。
- v1保持冻结；v2为本地中间候选，不上传、不交接为最终版本；首次未知模板失败发生在输出发布之前。v3当前用于工程/语义复审，不替代剩余许可与独立标签条件。

## 剩余逐域整改及阻塞

| 项目 | 未完成条件 / 下一动作 | 边界 |
|---|---|---|
| 历史产品24Case | 逐来源拍摄者/权利人许可；去元数据派生链；独立标签角色；028/041同split；032美妆类别说明 | 本轮未改图；授权未知，不放行 |
| 人脸40Case | 拍摄者与被摄者逐用途许可、before/after编辑史、跨批人物约束、独立标签/切分；013/017/021背景整改；009/020/022/025/026隐私确认；001/015 HEIF解码链 | 5项仍BLOCKED，其他CHANGES_REQUESTED；不训练或展示 |
| 合成22Case | P1-ADM-01用途许可与P1-ADM-04独立标签/掩码批准、split冻结；v3语义复审 | 工程验证不是正式准入 |
| Image2.5八组 | 用途许可之后构造Case/Manifest、独立真值、父子同split | exact_model_id=null不倒填，不付费重做 |
| 评论835候选 | C01许可及Tmall产品级URL；C02许可内行为证据；C03缺值保持null、不进入时间/购买分析；C04原始ID分割及源哈希；C05许可内近重复双审 | 全部BLOCKED；不推断真假，不重复无许可采集 |
| 评论C06实现 | 新增必填governance输入：候选SHA、逐产品覆盖、校准用途许可状态/凭据SHA、独立角色/时间、冻结split、约束组及实际跨商品reviewer同split校验 | 实现与负向测试完成待A复审；契约凭据引用不等于本端核实许可原件，不放行835候选 |

## 待权利人填写的证据项（每来源/人物组一份，私下回传）

来源组ID：待填；拍摄者/素材权利人角色：待填；制作者角色：待填；与审核A是否不同及依据：待填。

人脸被摄者许可与第三方背景情况：待填；编辑史/before-after角色：待填。

内部训练、比赛测试、比赛现场/视频/PPT/Demo展示、公开再分发分别填写允许/禁止/未确认及依据；授权凭据私有路径和SHA：待填；独立许可审核角色与含时区时间：待填。不得默认四类用途一致。

无法取得证据的项保持整改/阻塞，可撤出本期正式范围，不能填“已确认”替代证明。敏感身份/授权原件不入Git，私下回传至比赛数据目录。

## 记录同步

评论回传CLI现在必须额外传 `--governance <私有JSON>`。格式：schema_version=comment_return_governance_v1、candidate_sha256为实际CSV字节SHA；products每产品一行，含product_id、constraint_group、split（train/validation/test/null）、split_frozen、permission_status、allow_internal_calibration、permission_evidence_sha256、created_by_role、reviewed_by_role、reviewed_at。未批准许可保持pending/false；split不冻结填null/false，不伪造凭据。旧模板不可自动升为批准，新治理文件另存版本。未传governance的函数级旧结构检查明确governance_verified=false，不解锁校准；CLI拒绝遗漏。

专项合成/评论结构/治理27passed；评论治理负向覆盖候选改写、缺用途许可、坏凭据SHA、自审、无时区、未冻结、缺产品、约束组及reviewer跨split。先前全仓764passed/1xfailed发生在治理扩展之前，不作为扩展后的全仓结论。

治理扩展后全仓775passed/1xfailed；最后候选解析/哈希同一字节快照加固后，评论专项15passed再次通过。全仓Ruff及两实现文件mypy通过，总账含私有ZIP哈希及冻结原图库验证通过。未跑训练、正式效果评测或授权事实自动审批。

机器总账已登记A各域裁决及v3上传回执，生成摘要将queued说明更正为“待审核收口”，含整改/阻塞/待落库，不再写成A未审。库存分配与正式新增不变；本轮未逐行验证A完成表或下载A回传ZIP，逐域裁决据冻结报告登记。服务器与延期P2未推进。
