# 单图跨模态与9B候选调用链合流

2026-10-15 项目记忆与运行记录。基于 `main@78cf6e310005b418cf1bd17b849f6764234920c7` 的隔离分支，保留A的新前端、实时附件读取和单图报告展示。只本地提交，不推送、不部署、不进行新模型推理。

## 根因与改动

新前端已正确提交一张 `role=image` 图片，但runner把cross_modal绑定到Face成功结果。单图Face合法不适用时，跨模态环境检查、执行和台账都被跳过。此前通过的9B候选器也尚未进入main；仅删除Face条件无法接通该链路。

- `services/api/real_analysis.py`：单图仍以图片数量识别，兼容新UI的image和既有after角色；Face明确 `skipped/FACE_PAIR_NOT_APPLICABLE`，无运行时间、重试或输出证据。启用跨模态后，单图执行运行环境检查和OCR→cross_modal；只传实际生成的上游证据，不传不存在的Face文件。双图继续执行Face；真正Face失败时保留partial_failed和下游skip，OCR失败直接终止。保留main对单图证据缺失和unknown的报告语义。
- `services/api/config.py`、`scripts/run_xmodal_adapter.py`、`src/adapters/qwen9b_candidate.py`：接入此前已验收的显式9B候选配置。默认4B路由不变。9B一次分析/一次生成预算、失败也消耗预算、最大512新token、总序列4096、最长180秒、单卡BF16约束保持。
- `src/adapters/qwen9b_runtime.py`：从已验收本地runtime抽取推理需要的固定提示词、路径/模型/adapter身份验证及解码合同校验，避免带入训练或数据准备入口。与原实现等价的函数体保留；绝对runtime_root合同未放宽。配置和模型锁只含身份元数据，不包含模型、数据集或真实产物。
- `src/adapters/xmodal.py`：合流严格完整JSON/EOS/引用校验、生成尝试记录和真实候选模型标识。保留失败时unknown/fallback标记及原始失败输出；4B仍保留原有最多两次输出格式修正，9B固定一次。9B提示只输入原图、image_id、正文，OCR/Face/SigLIP证据进入系统报告，不混入9B提示。
- `src/adapters/ppocr.py`：保留此前真实验收必需的空OCR行过滤及计数，非空坏字段仍失败。使用配置的Python绝对路径启动子进程，不解析venv解释器符号链接，避免丢失pyvenv.cfg环境。
- `web/src/pages/AnalysisPage.tsx`：合法Face跳过显示“单图不适用／已跳过”；有独立视觉模块完成时同时说明人脸比较不适用。真正失败、未知跳过原因、重试或fallback不冒充不适用。
- `src/demo/replay.py`：只收紧合法Face原因码与零重试；兼容旧main的FACE_PAIR_REQUIRED及已验收的FACE_PAIR_NOT_APPLICABLE。历史主版本的合法cross_modal依赖skip仍可读取，不改写历史记录；失败/超时/fallback仍拒绝。

现有合同允许Run完成且某模块 `fallback_completed`。本轮保留该语义，报告/前端必须从模块fallback标记显示降级；没有将fallback改成成功模型判断，也没有把unknown当作失败或低风险证明。

## 配置与后续最小实机验收

默认不启用9B。后续仅在准备好的既有运行环境中设置：

```text
TRUSTLENS_RUNTIME_PROFILE=local_fallback
TRUSTLENS_XMODAL_ENABLED=true
TRUSTLENS_XMODAL_CANDIDATE_MANIFEST=<候选配置文件的绝对路径>
TRUSTLENS_XMODAL_PYTHON=<既有9B环境的Python路径，保留venv路径>
TRUSTLENS_XMODAL_SIGLIP_MODEL=<已有SigLIP目录>
```

候选配置结构：

```json
{
  "schema_version": "qwen9b_epoch1_product_candidate_v1",
  "runtime_root": "<接收方现有候选运行根目录的绝对路径>",
  "prompt_version": "epoch1-r2",
  "max_new_tokens": 512,
  "max_attempts": 1,
  "deployment_status": "candidate_not_default"
}
```

根目录布局保持 `model/`、`prepared/approved83-dev4-schema-r2-20261013/`、`runs/approved83-dev4-epoch1-20261013-r1/adapter/`。使用既有获准材料和原始哈希，不构造替代receipt。OCR配置继续使用既有环境；单图不要求安装Face资源。候选模式每进程只允许一次分析，包括失败尝试；这是原验收预算，不是多用户服务吞吐方案。

必须同时携带本提交的 `models/qwen9b-evidence-lora.lock.json`、既有OCR/跨模态锁和 `configs/evidence_lora/` 两份固定合同。模型锁沿用既有LF规则；两份候选合同保留已验收的原始字节（含CRLF），通过 `-text` 禁止Git换行转换，避免改变冻结SHA。候选解码合同要求Transformers 5.14.1，其余实际推理依赖沿用此前验收环境；本轮没有安装、更新或下载依赖。

后续若要确认新UI→真实9B：固定本提交与环境，使用一份已授权单图+正文，经新UI提交一次，核对OCR执行、Face合法N/A、9B实际生成、Run/Report绑定及真实附件读取。保留unknown和不足证据。该服务器/GPU验收**本轮未执行**，不将既有两例服务器成功或本轮合成测试改称新端到端成功。

## 针对性验证

Python 3.11.15、pytest 9.1.1、Pydantic 2.13.4、torch 2.11.0+cu128、Transformers 5.14.1；前端使用现有Vitest 4.1.10依赖。所有torch张量均在CPU，模型加载器用脚本替身；无模型权重、无GPU调用。HTTP使用ASGITransport进程内请求，无监听端口。

- API/调度/回放27项：上传原图multipart→读取Case→分析→Report/Evidence；image/after角色、默认/显式候选路径、Face不适用、unknown、fallback显式保留、OCR失败阻断、失败预算不可重用；双图顺序与证据参数不回退，Face真实失败仍阻断；合法及非法回放门禁。
- 候选器/适配器53项：固定manifest与提示身份、输入字节、单次预算、512token/EOS与JSON、异常输出与回退、CLI候选选择、OCR空行及非空坏行。
- 双图与生成14项补验：双图adapter真实序列化的合成证据、4B格式重试、EOS配置、输出前缀与引用拒绝。
- 前端24项：单图请求构造、表单上传/重试和材料身份，新状态文案及失败/回退不误标。
- 限定改动文件Ruff检查通过；未运行全仓测试、全量构建或服务器验收。

可从仓库根目录使用已安装环境复验（不需要模型）：

```text
python -m pytest -q tests/api/test_single_image_analysis.py tests/api/test_real_analysis.py -k "single_image or rag_and_xmodal_run_in_order or face_failure or face_runner_structured_failure"
python -m pytest -q tests/api/test_replays.py -k legal_face_skip
python -m pytest -q tests/unit/adapters/test_qwen9b_candidate.py tests/unit/adapters/test_xmodal.py tests/unit/adapters/test_run_xmodal_adapter.py tests/unit/adapters/test_ppocr.py -k "candidate or generation or parse or failure or fallback or blank or malformed or empty_ocr"
```

前端在web目录执行 `pnpm test src/pages/AnalysisPage.test.tsx src/pages/SubmissionPage.test.tsx src/data/submission.test.ts`。本次隔离工作树通过外部Vitest配置引用已有依赖，未安装或修改依赖。

原命令与本地完整日志位于工作区相对目录 `output/single-image-xmodal-integration-20261015-r1/`，不进入Git。首轮两个合成夹具缺少跨模态原始附件被现有哈希门禁拒绝，补齐夹具后通过；新增fallback测试最初误期望Run=partial_failed，按现有Run完成/模块fallback合同修正断言，未放松产品门禁。沙箱Python导入停滞和Vitest缓存rename失败后，仅将这些CPU测试放到本机进程运行。

## 范围与项目记忆

本轮不实现异步进度，不变更API schema，不触碰原活动工作树的代码/数据，不搬入训练工具、真实模型、凭据、私有数据或历史产物，不上传、不推送、不通知独立审阅。后续待办仅为统一提交部署后的一次新UI真实单图验收。该记录与README同步本日推进情况；不新增或改变自动化任务。
