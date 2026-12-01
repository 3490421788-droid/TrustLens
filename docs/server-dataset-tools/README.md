# Server dataset tools

Python3.11+标准库工具，无torch、Pillow或模型依赖，无自动训练。
源码 scripts/server_dataset_tools.py 可以直接复制到主包tools/目录使用。
使用DATA实际 `trustlens.server_dataset.sample.v1` JSONL；不改样本、标签、原split。

## 解压与校验

先按交付清单核对ZIP大小与SHA256，再解压到新空目录。实际私包由DATA交付，
此工具不下载模型或私包，不修改文件，不自动重新切分或从主包制造test。

Linux（新目录，父目录已经存在）：

~~~bash
sha256sum server_dataset.zip
python -m zipfile -e server_dataset.zip ./dataset-new
python tools/server_dataset_tools.py validate --root ./dataset-new --manifest master_index.jsonl
# 子包独立解压后的读法，所有assets相对于此根
python tools/server_dataset_tools.py validate --root ./train-new --manifest manifest.jsonl
~~~

Windows PowerShell（UTF-8，路径均加引号）：

~~~powershell
Get-FileHash -LiteralPath '/path/to/transfer/server_dataset.zip' -Algorithm SHA256
Expand-Archive -LiteralPath '/path/to/transfer/server_dataset.zip' -DestinationPath '/path/to/datasets/dataset-new'
python tools/server_dataset_tools.py validate --root '/path/to/datasets/dataset-new' --manifest master_index.jsonl
python tools/server_dataset_tools.py validate --root '/path/to/datasets/train-new' --manifest manifest.jsonl
~~~

以真实交付包内部顶层为root，不重复嵌套ZIP外层目录；包内工具路径以交付映射为准。
仓库中运行同一源码可用 `python -m scripts.server_dataset_tools` 替代直接脚本。
CLI成功exit0，错误exit1；JSON报告分开列errors和warnings，并统计task/split。
有warnings的exit0不等于可以训练、可以正式评估或文件已成功图像解码。

## Schema

每行字段：schema_version、sample_id、task、split、group_id、可选group_ids、
parent_ids、assets、source、labels、use、admission、split_evidence。
额外uses/restrictions或其它JSON metadata原样保留，不当成动态权限系统。
支持train/validation/test/blind_test/unsplit/reference。

资产为 `{path,bytes,sha256,role,media_type,decode_status}`，path是包根相对POSIX
路径、bytes非负整数、sha256为64位小写十六进制、role为input/annotation/reference。
可选not_available必须是bool。不会沿资产的symlink/Windows reparse point读取。
拒绝绝对路径、盘符、反斜杠、../、空路径段、./及控制字符。

标签为 `{dimension:{value,status,kind,evidence}}`；value可以是多标签数组、null
或原JSON值，不硬编码成单字符串。status支持reviewed/weak/indeterminate/unlabeled/
proposed/not_applicable；kind支持factual_truth/manipulation_provenance/claim_type/other。
source包含dataset/original_id/origin和可选evidence_paths；这些证据字段为来源引用，
不假定是包内资产或自动读私人来源根。资产完整性只对assets声明做检验。

use包含category、allowed_tasks、notes，category支持supervised_train/evaluation_eligible/
pipeline_smoke/reference/unlabeled/quarantined；admission保留state/basis，
split_evidence保留original_split/frozen/evidence。工具不计算新的准入状态。

## 检查内容和范围

- 全部声明资产以1MiB块流式计算size/SHA，重复路径只计算一次；metadata参与
  分组检查保留在内存，不把图像或文本正文全部读入内存。
- 检查JSON/schema/重复样本ID、缺文件、错误size/hash、路径越界。
- task内group_id及group_ids、已知parent连接在train/validation/test/blind_test
  跨集冲突报error；input SHA跨集也报error。相同内容different filename仍可检出。
- 若冲突涉及隔离记录且非隔离成员仅一个split，则冲突为warning；保留原split和
  use.category=quarantined，绝不自动move/relabel。quarantined/reference空assets需
  显式ready=false，允许并标not-ready；其它可用记录至少一个实体asset。
- 未知parent报UNRESOLVED_PARENT；跨task已知parent报CROSS_TASK_PARENT_LINK。
  全局group/parent图与input SHA跨task跨split另报SYSTEM_* findings，需结合目标/
  来源证据判断，不静默忽略或自动宣布多任务无泄漏。
- reference/unsplit不纳入train-vs-evaluation冲突；annotation/reference重复只报
  AUXILIARY_SHA_CROSS_SPLIT，不把weakmask或相同说明文件当输入泄漏。
- PNG/JPEG/GIF/WebP/BMP/TIFF、AVIF/HEIC/HEIF仅做magic检查，后者检查ISO-BMFF
  ftyp及前64bytes内avif/avis/heic/heix/mif1/msf1品牌；LFS pointer无论hash是否匹配都不能
  作为ready资产通过。标not_available或decode_status=not_available/missing/lfs_pointer/
  unavailable/decoder_unavailable的资产报not-ready warning；未显式标不可用的
  缺文件/LFS/magic错误为error。原HEIC bytes存在而解码器缺失时保留role=reference/
  decode_status=decoder_unavailable，不伪称文件missing或已可训练。
  magic正确不代表图像可解码：Pillow实际解码由DATA执行，decode_status原样返回。

主包master_index.jsonl的资产路径为packages/<split>/assets/...；各独立子包
manifest.jsonl中为assets/...。同一接口以不同root运行，不能擅自加第二层前缀。
仅校验单个子包不能证明全量跨split无泄漏；最终必须再对主master做一次全局验证。
跨split冲突检查基于当前master中出现的声明，不猜测尚未提供的其它数据包。

## 盘点读取与可用输入选择

~~~python
from scripts.server_dataset_tools import iter_samples

for sample in iter_samples("/srv/data/full", "master_index.jsonl",
                           task="image_manipulation", split="train"):
    metadata = sample.metadata  # 标签状态、用途、来源、限制全部保留
    paths = sample.asset_paths  # 与assets顺序一致的Path，不自动打开/解码/训练
    # 调用方根据原用途/标签状态/不可用状态选择消费，不把weak升级为真假GT。
~~~

上面的iter_samples是盘点审阅API，不能直接作为训练Dataset。
默认先完整校验包，再流式返回所选metadata；包含所选split的quarantined/unlabeled
样本，不会偷偷丢掉它们。调用方必须检查use、admission、decode_status和not_available。
`validate=False`仅供显式诊断跳过全包完整性校验，仍检查schema/相对路径；不得把
未校验读取称验证通过。工具无批准训练或评估的语义，也不自动屏蔽原有用途限制。

后继训练数据读取应显式选择use_categories，并使用iter_usable_samples。
它过滤quarantined、ready=false、无input、缺失/LFS/not_available输入，返回原标签
与限制，不替调用方决定标签监督资格。其input_paths只包含输入，annotation仍可能
不可用，不要把全部asset_paths交给图像模型。未标注任务可显式选unlabeled，
不得为了可用计数把weak/未标注改为真假GT。

~~~python
from scripts.server_dataset_tools import iter_usable_samples

for sample in iter_usable_samples("/srv/data/full", "master_index.jsonl",
                                 task="claim_type", split="train",
                                 use_categories={"supervised_train", "pipeline_smoke"}):
    texts = [p.read_text(encoding="utf-8") for p in sample.input_paths]
    original_labels = sample.metadata["labels"]  # status/kind/value均保持原值
    # 调用方按task原始标签合同构建监督，不在这里从weak生成真实性GT。
~~~

图像读取示例（仅用于已经有Pillow的训练环境；本工具不安装依赖）：

~~~python
from PIL import Image
from scripts.server_dataset_tools import iter_usable_samples

for sample in iter_usable_samples("/srv/data/full", "master_index.jsonl",
                                 task="image_manipulation", split="train",
                                 use_categories={"supervised_train"}):
    for path in sample.input_paths:
        with Image.open(path) as image:
            pixels = image.convert("RGB").copy()  # 实际打开图像，不只是列metadata
    # 只读取原label状态，不将weakmask/来源标签当成真假GT。
~~~

任务名称需用实包中的task，不据示例自动生成新任务。完整inventory samples和
按明确category筛选的usable task/split计数应分别报告；前者绝不称全可训练。

只列metadata：

~~~bash
python tools/server_dataset_tools.py list --root ./dataset-new --manifest master_index.jsonl --task image_manipulation --split test
~~~

HDA no_distribution/noncommercial/externalaux_only/nonformal_eval等限制保持原状，
由DATA留在本地server子包、不随共享Drive分发；工具不替代包装边界。EMFD既有
train/validation/test划分保持。Case weakmask仅annotation；未标注样本只返回现状。

## 复现工具测试

~~~bash
python -m unittest discover -s tests -p test_server_dataset_tools.py -v
~~~

测试全部为临时invented文件，无原始测试正文、真实私包、权重或训练读取。
Windows Python3.11已实际验证；Linux命令为跨平台读法设计，未声称Linux实机复验。
不做自动torch Dataset胶层：标准库迭代可直接接后继任务自有Dataset，避免强加依赖。
