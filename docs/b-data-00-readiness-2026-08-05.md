# B-DATA-00 数据就绪检查

> 检查日期：2026-08-05
> 任务目标：准备12个完整冒烟案例
> 当前结论：已有视觉素材可覆盖12个场景，但尚不是完整 Case；等待 A-SCHEMA-01 冻结初始 Schema 后再生成正式 JSON，避免双份合同。
>
> **2026-08-06 后续：**A-SCHEMA-01 已接入 B 整合分支，12 个 `smoke_v1` Case、Manifest、弱多边形掩码和独立复核队列均已生成，机器校验与提交包哈希链通过。本文件保留为生成前的历史就绪记录，完成情况见 `docs/implementation_records/b-data-00-2026-08-06.md`。

## 1. 现有素材检查

执行：

```powershell
python scripts/validate_dataset.py data/source_material/synthetic_image_pairs_v1 `
  --output artifacts/source_pairs_validation_2026-08-05.json
```

结果：

| 项目 | 结果 |
|---|---|
| Manifest 记录 | 15 |
| 唯一 pair | 15 |
| 文件或字段错误 | 0 |
| 校验状态 | `passed_with_warnings` |
| 像素级掩码 | 0/15 |
| 素材属性 | baseline 和 manipulated 均为全合成图 |

警告属于已知能力边界：这些素材不能证明自然真实图与 AIGC 图的检测准确率，也不能计算 IoU 或 Pixel-F1。

## 2. 12例候选覆盖

以下选择只冻结来源与场景覆盖，不提前创建 Case、Run、Report 或 Evidence 字段：

| 候选 Case | 来源 | 主要场景 | 后续必须补充 |
|---|---|---|---|
| `case_smoke_001` | `pair_001` | 痘痘消除与磨皮 | 正文、评论、元数据、区域标注 |
| `case_smoke_002` | `pair_004` | 皱纹与法令纹弱化 | 时效宣称、区域标注 |
| `case_smoke_003` | `pair_005` | 黑眼圈与眼袋弱化 | before/after 文案、区域标注 |
| `case_smoke_004` | `pair_006` | 光照与曝光误导 | 图片质量和可比性标签 |
| `case_smoke_005` | `pair_008` | 泛红与敏感斑驳消除 | 功效宣称、区域标注 |
| `case_smoke_006` | `pair_009` | 产品标签虚假功效文字 | OCR 文字跨度、宣称标签 |
| `case_smoke_007` | `pair_010` | 虚构临床证明 | OCR 文字跨度、来源缺失说明 |
| `case_smoke_008` | `pair_011` | 虚构专家背书 | OCR、人物/徽章区域、限制说明 |
| `case_smoke_009` | `pair_012` | 产品替换 | 产品区域标注、图文一致性标签 |
| `case_smoke_010` | `pair_013` | 手臂色斑与雀斑消除 | 身体皮肤区域标注 |
| `case_smoke_011` | `pair_014` | 下颌几何变形 | 轮廓区域标注、对齐限制 |
| `case_smoke_012` | `pair_015` | 实验室/白大褂临床语境伪造 | 背景、服装和语义限制说明 |

未首批采用 `pair_002`、`pair_003` 和 `pair_007`，因为它们与首批皮肤修饰或光照场景重复；保留用于后续同组变体和鲁棒性测试。

## 3. Schema 冻结后的执行顺序

1. 以 A-SCHEMA-01 导出的 JSON Schema 为唯一结构源；
2. 为12例补齐正文、1—6张图片、评论或明确缺失标记、元数据和来源许可；
3. 对局部篡改案例补人工多边形或可复核掩码，不能把简单像素差直接冒充真实标注；
4. 生成 `data/dataset_manifest.jsonl`，保持来源组与 split 不泄漏；
5. 使用 `scripts/validate_dataset.py` 校验，并补充0图、7图、路径穿越、掩码尺寸错误和字段缺失测试；
6. 生成赛事建议格式 ZIP，再进行另一台电脑解压与哈希复验。

## 4. 当前任务状态

`B-DATA-00` 仍为准备中，不能标记完成。已完成的是来源素材校验和12例覆盖选择；正式 Case JSON、掩码、DatasetManifest 和校验报告必须等待 A-SCHEMA-01 合同冻结。
