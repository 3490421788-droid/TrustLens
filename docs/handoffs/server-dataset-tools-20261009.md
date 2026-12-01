# 服务器全量数据通用工具：固定交接

产品分支 `codex/server-dataset-tools-2026-10-09`，产品
`23af429a06ee2b37e5baed038767c7d502a4cc0a`，直接父
`98effd279e3eaacb1be344434e4f5a1f2dd49b81`；精确3A：
scripts/server_dataset_tools.py、tests/test_server_dataset_tools.py、
docs/server-dataset-tools/README.md。产品已push/ls-remote核验。
本文件在独立 `codex/server-dataset-tools-handoff-2026-10-09` 分支直接附加产品。
未改sharedroot、原素材、原测试正文、旧产品/attempt或模型。

## 可交付行为

DATA实际schema `trustlens.server_dataset.sample.v1`。支持六split、task、group_id/
group_ids、parent_ids、多值labels及status/kind、source、use/admission/split_evidence，
保留其它uses/restrictions等元数据。路径全部包根相对POSIX，主master使用packages
前缀、独立子包使用自身根，不能自动二次加前缀或重新切分。

标准库CLI校验JSON/schema、路径越界/链接、声明资产size/SHA/缺文件、重复ID、
task内分组/父关联/input SHA跨train/validation/test/blind_test；隔离冲突warning
保留原split，reference/unsplit不误当train。annotation/reference重复只报告。
跨task同源/已知父关联/input SHA跨集另有system findings，未知父unresolved，
不静默宣称多任务无泄漏，不替代独立用途裁决。

常见图像magic含PNG/JPEG/GIF/WebP/BMP/TIFF及AVIF/HEIC/HEIF的ftyp brands。
LFS指针不能作为ready图像通过；明确not_available或missing/lfs_pointer/
unavailable/decoder_unavailable则not-ready warning保留。quarantined/reference
空assets必须ready=false，不能称可训练。完整图片解码由DATA做，工具magic正确
不等于解码成功，不装Pillow插件或读取模型。

`iter_samples`为全量审计API；`iter_usable_samples(...task,split,use_categories={...})`
为显式用途的可读输入选择器，排除quarantine、ready=false、无input、缺失/
LFS/不可用输入。Sample.input_paths只输入。两者原标签/用途/限制保持，不把weak/
OCR/proposed/未标注升级为真假GT，不推导metric资格或自动启动训练。
README含实际打开文本与Pillow图像的后继消费示例，Pillow不属于工具依赖。
inventory samples与明确category选择后的usable task/split counts必须分别报。

## 实际验证与最短复现

~~~powershell
python -m unittest discover -s tests -p test_server_dataset_tools.py -v
python -m ruff check scripts/server_dataset_tools.py tests/test_server_dataset_tools.py
python -m ruff format --check scripts/server_dataset_tools.py tests/test_server_dataset_tools.py
~~~

实际19项invented标准库unittest PASS（0.853s）；Ruff check/format和diff --check PASS。
覆盖完整六split、原多值弱标签/限制保持、主master与独立子包相同实体路径、缺失、
size/hash错、路径越界、schema缺项/重复JSON/空manifest、group/group_ids/parent泄漏、
未知parent、input跨集重复、aux重复与unsplit、隔离原split、cross-task system findings、
LFS、magic及missing-not_available、重复ID、CLI exit/输出、AVIF/HEIC、reference空资产、
inventory3与usable1明确区分及实际读取合成输入bytes。

Python3.11.15、标准库运行；Ruff0.16.1仅开发校验工具，无运行依赖。
Windows实际验证；Linux/Windows解压、校验及加载命令见README，未声称Linux实机
运行或DATA真实全量包已通过。本窗未读DATA私人素材/包、未载权重、未启动训练。
产品已给DATA从固定Gitblob嵌主包并对真实master及所有子包运行消费者；真实实包
结果与数据交付由DATA/统筹独立收口，不能把本19合成PASS称全素材可训练。

原16/17合成通过后按schema反馈补接口至19项；第一次Ruff4项import/next建议与
随后format检查失败原流保留，修复后重跑。capture前的会话探索/一次apply_patch
匹配失败为NOT_CAPTURED，不把后续新读取冒充最早探索原流。

## 原始证据和跨机映射

源码Gitraw：scripts/server_dataset_tools.py，20,142bytes，SHA256
c68062ff3e83436da2b605cb633a32213cce6a6d9003539b6b01114d98134ccd。
测试Gitraw13,298bytes，SHA256
13096048f87e1a293155d0ef6b499b5fbf41afc3699b5f773fbe9ec940679295。

- server-dataset-tools-20261009-original-evidence.zip（私有分享链接已移除）
- Drive ID：1jQbRv_w9b_h5iDvhHNmrZma7h_8wuI0d；比赛数据目录，未改共享权限。
- 37,393bytes；SHA256 17b37be3ddde576eedf4de076017a1307e92ea48a312f808224591c27e6fc309。
- 69members；逐成员size/SHA和CRC PASS；cutoff2026-10-09T14:12:23.894780+00:00。
- 上传前同名空，upload success，上传后name/size/parent一致；服务端未返回SHA，
  接收方应下载后独立校验上述本地包hash。
- manifest.json逐项大小/hash及<REPO_ROOT>/<PYTHON_3_11_15>/<EVIDENCE_ROOT>映射；
  *.private-process.json保留完整实际命令/cwd/环境/起止/退出码；*.stdout.bin/
  *.stderr.bin原始字节，包括中间失败。原公共product源读取亦在包内。
- 无真实图片/正文/限制数据/模型/checkpoint/凭据；不进入Git/Git LFS。

本包只工具原流；真实资料主包和HDA local-only子包由DATA独立制作。HDA限制
保留且不随共享Drive分发，EMFD既有划分保持，不新增真人来源或强造test。
关键成果由统筹统一给A，本窗不直接通知A或加逐步审批流程。
