# A 私有人脸候选工具复验日志摘要

日期：2026-09-14

```text
product_sha=bb36fcf7d7ee42491c57c124367726eac4932ec4
record_sha=78b25f5fd9bd065078ab5eebc85e91c1400756ec
record_parent=bb36fcf7d7ee42491c57c124367726eac4932ec4
source_export_file_count=638
source_export_sha256=83763508c14cc2467277913320d6faabd60880a48921c615e888af80edb1194d
git_diff_check_exit=0
git_lfs_fsck=OK
```

## 下载包

```text
zip_size=10371
zip_sha256=86f60e51348021614ab761e2d1a29ff0bb4e2ecb0106a9154eb2961345f4ecd8
member_count=3
managed_member_count=2
outer_receipt_checks=true
managed_names_exact=true
crc_error=null
duplicates=[]
unsafe_paths=[]
symlinks=[]
encrypted=[]
```

## 真实正向

```text
prepare_exit=0
verify_only_exit=0
source_file_count=179
candidate_dataset_file_count=179
candidate_wrapper_file_count=180
case_count=40
source_case_count=40
image_count=96
person_group_count=31
source_equals_candidate=true
receipt_equals_source=true
receipt_byte_equal_to_bundle=true
candidate_receipt_size=33544
candidate_receipt_sha256=d65c218e5d57651ca60c0a85e7400156f662e86e300444a4330a09c5f8aaa466
```

## A 独立负向摘要

```text
receipt_field_mutations=18/18 rejected: RELEASE_FINAL_RECEIPT_CHANGED
extra_file=DATASET_EXACT_MEMBER_SET_MISMATCH
extra_empty_directory=DATASET_EXACT_MEMBER_SET_MISMATCH
missing_candidate_receipt=DATASET_MISSING_MEMBER
missing_dataset_member=DATASET_MISSING_MEMBER
existing_target=RELEASE_OUTPUT_ALREADY_EXISTS
overlapping_path=RELEASE_PATH_NOT_PRIVATE_OR_OVERLAPPING
unsafe_version=RELEASE_VERSION_UNSAFE
target_change_before_receipt=DATASET_IDENTITY_CHANGED
target_change_receipt_exists=false
hardlink=DATASET_HARDLINK_REJECTED
junction_reparse=DATASET_LINK_REJECTED
failure_after_receipt=RELEASE_FINAL_MEMBER_CHANGED
failed_receipt_exists=true
verify_failed_receipt_directory=PREPARED_RECEIPT_HASH_MISMATCH
unexpected_accepts=[]
```

复制期间 Case、图片、Manifest、governance 和 dataset receipt 五类源修改由新增专项逐项拒绝。

## 自动化结果

```text
focused_pytest=14 passed in 26.35s
focused_exit=0
full_pytest=878 passed, 1 xfailed in 121.41s
full_exit=0
ruff_check=All checks passed
ruff_check_exit=0
ruff_format=2 files already formatted
ruff_format_exit=0
warning_count=0
```
