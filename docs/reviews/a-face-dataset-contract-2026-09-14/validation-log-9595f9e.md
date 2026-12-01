# A 动态 P1 定向复验日志摘要：9595f9e

日期：2026-09-14
产品基线：`9595f9e22718a2eaa17cc4a4611ffb458523bb7b`

## 提交关系

```text
472e312794513dfd1868998fc8c98eb538228efc 9595f9e22718a2eaa17cc4a4611ffb458523bb7b docs: freeze A dynamic contract retest checklist and private uploads
9595f9e22718a2eaa17cc4a4611ffb458523bb7b 0e04f1794e78af61b5ad955fa1123360a18ca3f0 fix(data): freeze face validation bytes and enforce exact members
```

## 包检查

```text
outer_zip_size=96519823
outer_zip_sha256=2544d456d8ff3c93aec66ccb480291bee5f54909fc8af6d1cdb41a3266f91eba
part_count=6
reassembled_size=96490584
reassembled_sha256=b8131a04d55de4d67553cafe1bb7dff819612a50c7c649fd6b21f6fc5267d2d2
inner_member_count=20
inner_image_member_count=18
inner_json_members=image_index.json,receipt.json
unsafe_paths=[] duplicates=[] symlinks=[] encrypted=[] bad_crc=null
text_v2_size=120007
text_v2_sha256=56f40b00a28d066cc78616c3dfa5a80d3b1187ad63b62123d35d84e460b03fa4
frozen_image_matches=96/96
```

## 合法正向实包

```text
prepared_file_count=179
canonical_case_count=40
source_case_count=40
image_count=96
person_group_count=31
validator_exit_code=0
status=private_preparation_gates_passed
validation_boundary=owned_immutable_bytes_final_identity_checked
formal_new_cases=0
formal_metric_eligible=false
```

## A 独立动态探针

```text
mid_validation_replace_case=DATASET_IDENTITY_CHANGED
mid_validation_replace_manifest=DATASET_IDENTITY_CHANGED
mid_validation_replace_image=DATASET_IDENTITY_CHANGED
mid_validation_replace_governance=DATASET_IDENTITY_CHANGED
mid_validation_replace_receipt=DATASET_IDENTITY_CHANGED
mid_validation_replace_source=DATASET_IDENTITY_CHANGED
same_bytes_inode_replacement=DATASET_IDENTITY_CHANGED
early_extra_case=DATASET_EXACT_MEMBER_SET_MISMATCH
early_extra_image=DATASET_EXACT_MEMBER_SET_MISMATCH
late_extra_case=DATASET_IDENTITY_CHANGED
late_extra_image=DATASET_IDENTITY_CHANGED
missing_receipt=DATASET_MISSING_MEMBER
missing_case=DATASET_MISSING_MEMBER
missing_image=DATASET_MISSING_MEMBER
```

## 自动化门禁

```text
focused_pytest=39 passed in 30.16s
focused_exit_code=0
full_pytest=864 passed, 1 xfailed in 69.61s
full_exit_code=0
ruff_check=All checks passed
ruff_check_exit_code=0
ruff_format=5 files already formatted
ruff_format_exit_code=0
git_diff_check_exit_code=0
git_lfs_fsck=OK
git_lfs_fsck_exit_code=0
```

以上为 A 本机独立结果；B 的清单结果仅用于确定待验范围，没有替代 A 的本机执行。
