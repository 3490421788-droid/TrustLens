# 全图掩码用途修复（2026-10-11）

`case_smoke_004`、`case_smoke_012` 的 PNG 掩码前景覆盖率均为100%，却在 metadata 中声明 `weak_polygon_v1` 且适用于 `qualitative_localization`。原校验器只检查尺寸、模式、非空和解码，未读取能力 metadata，因而给出误导性的全量通过。修复将这两案明确限定为全局可比性检查和接口冒烟，并恢复按实际像素及文件身份验证用途的约束。

修复基线：`6d66c5d9730e92c113aef2101b3938beefe03485`。用户已明确授权这项小范围修复与正常推送 main。未整批合入历史分支。

## 六条错误逐项闭合

以下三项在004和012各出现一次，共六项；没有忽略或降级任何一项。

| 原错误 | 修正 | 验证 |
| --- | --- | --- |
| full mask requires global_comparison_mask_v1 | 两案 annotation_type 改为该类型 | 当前和固定历史策略均重新检查真实全图像素 |
| suitable_for enables qualitative_localization | 移除局部定位，改为 global_comparability_review，保留 adapter_smoke | 非法启用局部定位、Pixel IoU/F1、训练金标均有负向回归 |
| not_suitable_for missing qualitative_localization | 显式补充禁用局部定位，保留三项金标/像素指标禁用 | 缺失禁止项仍失败，不按标签字符串放行 |

两张PNG保持原字节：004 SHA-256 `73af3a9bd9fda409a40c15afb23854a686a07b8d16b6b87f4d76bde59131cb40`；012 SHA-256 `0004a0ba0bf2926b79a3b2e5e7f856370544678033dba89b02757bd1611ff3fb`。没有重画局部区域或恢复未经本次核验的历史局部掩码。

## 改动范围与保护

- 两个 `.meta.json` 只调整 annotation_type、suitable_for、not_suitable_for，并补全图能力限制说明。review_status、目标图片和mask SHA保持。
- `scripts/validate_dataset.py` 验证metadata存在、对象/用途列表格式、Case ID、目标图ID/SHA、mask相对路径/SHA和尺寸；对所有全满mask应用禁用策略，不硬编码这两个Case。partial weak也不得声明像素指标或训练金标，global类型即使不满也不能启用局部定位。
- `scripts/build_smoke_cases.py` 按生成mask真实覆盖情况输出全局或弱局部用途，避免重建再次引入同一错误；未在真实目录运行构建器。
- `tests/test_validate_dataset.py` 覆盖非法用途、身份错配、缺失/损坏metadata、1值全满mask、合法部分弱区域、弱标注不得升金标、构建器全局/局部结果及当前仓库12案。
- 许可声明、Manifest、Case正文/评论、真值审核状态、group/split和原图均未修改；没有训练、部署、分支清理或第三方联系。

## 历史证据与当前复验

历史产品 `f455e01e7d7dbfa7e5e64fc1a8a858f646670f07` 含metadata策略，A在 `f25b26fffdeb3ebbe0387053583e7bdd4e618170` 记录其工程/跨机PASS。历史修复不是本次基线祖先，不能把该PASS直接当作当前文件已满足。修复前使用该固定validator读取当前数据得到上述6错误；修复后同一历史策略和当前validator均为12 Case、24图、12 mask、0错误/0警告。这是本次新跑，不冒充8月原始日志。

专项 **29 passed**；本地完整CPU回归 **1300 passed、11 subtests passed、0 skipped/xfail**（123.27秒）；Ruff通过、Mypy67源文件通过。前端本次21测试通过，lint和生产构建通过。修复前后64个其他工作树的HEAD/状态/脏文件哈希、86个受保护数据文件（包括原图、mask、Case、Manifest/队列）保持一致。最终远端SHA及其CI须在正常推送后另核，不沿用旧绿灯。

原首次测试启动因沙箱临时目录不可写而出现1通过/27 setup errors，指定隔离basetemp后恢复；不是以删测试或跳过掩码规则获取绿灯。

复现命令（项目已有Python环境，无需下载模型）：

```powershell
python -m pytest tests/test_validate_dataset.py -q -ra --basetemp <NEW_TEST_TEMP>
python -B scripts/validate_dataset.py data --output <REVIEW_OUTPUT>/dataset.json
python -m ruff check src services scripts tests
python -m mypy src services
# 设置CUDA_VISIBLE_DEVICES为空、HF_HUB_OFFLINE=1、TRANSFORMERS_OFFLINE=1
python -m pytest tests scripts/server_dataset_pack/test_build.py -q -ra --basetemp <NEW_FULL_TEST_TEMP>
# web目录：pnpm test；pnpm lint；pnpm build
```

本次只纠正能力标注和工程校验，不证明素材生成器确切版本、独立事实真值、像素定位性能或服务器实机能力；当前素材准入/用户授权保持有效。
