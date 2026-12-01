# A 私有人脸消费门禁复验日志摘要

日期：2026-09-14

```text
product_sha=8eb4b383a51285cf90bb8147b9ee18c656672e05
record_sha=7846a24fadfc3fd4bdbfa735efc35503eb47cb76
record_parent=8eb4b383a51285cf90bb8147b9ee18c656672e05
source_export_file_count=647
source_export_sha256=c081750674fc549278ca8f124f2e1bf6a00655ca7599a84bef38a65fb49f5e95
```

## 包与申请

```text
zip_size=12373
zip_sha256=e160bf8cd8ab23433c30816e0ce7ae9183d6a3083194b5652990cd7d1d17aa73
zip_member_count=3
zip_crc_error=null
outer_receipt_checks=true
duplicates=[] unsafe_paths=[] links=[] encrypted=[]
request_size=69571
request_sha256=48ea4d99c08b1c7cb4e5635d893514955669bb66db18d2f000845ce3cef26928
request_bundle_equal=true
case_policy_count=40
unique_case_ids=40
person_group_count=31
file_count=179
internal_unlabeled_allowed_count=40
all_train_frozen=true
all_weak_indeterminate=true
all_non_metric_nonformal=true
```

## 当前生产 registry

```text
registry_computed_sha256=49e65622991add53b0d5f2a82048d9657503d4b34297bac0f53d724d0d40b13e
registry_constant_sha256=49e65622991add53b0d5f2a82048d9657503d4b34297bac0f53d724d0d40b13e
registry_fingerprint_match=true
status=PENDING_INDEPENDENT_ADMISSION_REVIEW
consumer_authorized=false
case_ids_count=0
```

## A 独立负向

```text
production_pending_no_read=INDEPENDENT_ADMISSION_REQUIRED
unknown_purpose_no_read=CONSUMPTION_PURPOSE_DENIED
registry_mutations=9/9 ADMISSION_APPROVAL_NOT_FROZEN
unknown_case=CASE_NOT_ADMITTED
changed_request_sha=ADMISSION_REQUEST_IDENTITY_CHANGED
changed_case_ids=ADMISSION_REQUEST_IDENTITY_CHANGED
changed_data_version=RELEASE_FINAL_RECEIPT_CHANGED
changed_candidate_receipt=RELEASE_FINAL_RECEIPT_CHANGED
changed_case=FROZEN_CANONICAL_CASE_MISMATCH
changed_image=FROZEN_IMAGE_HASH_MISMATCH
extra_member=DATASET_EXACT_MEMBER_SET_MISMATCH
dynamic_manifest_change=RELEASE_FINAL_MEMBER_CHANGED
unexpected_accepts=[]
test_only_owned_member_count=3
test_only_all_values_bytes=true
test_only_mapping=mappingproxy
test_only_contains_source_cases=false
```

## 自动化门禁

```text
focused_pytest=6 passed in 6.39s
focused_exit=0
first_full_with_long_basetemp=882 passed, 2 failed, 1 xfailed
long_path_failure_boundary=.trustlens-upload-claims/publishing.<64hex>.json FileNotFoundError
short_path_targeted_retry=2 passed in 0.35s
final_full_short_basetemp=884 passed, 1 xfailed in 120.36s
final_full_exit=0
ruff_check=All checks passed
ruff_format=2 files already formatted
git_diff_check_exit=0
git_lfs_fsck=OK
warning_count=0
```
