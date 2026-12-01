# A 宣称类型开发冒烟 v3 定向复验日志

```text
review_date=2026-09-15
product_sha=1fdbbed51165392cf41ec9a215dcba433129c089
product_parent=ca2a13a9d930649efa7937d580f82444f01deeca
v3_size_bytes=94573
v3_sha256=3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140
v3_lines=60
regenerated_byte_equal=true
unique_sample_ids=60
unique_text_sha256=60
hash_span_errors=0
efficacy=10
absolute=10
time_bound=10
medical=17
endorsement=10
medical_endorsement_overlap=7
zero_label_count=10
development_only=60
approved_labels_null=60
training_authorized_false=60
```

## 裁决

```text
v3_bytes_and_labels=PASS
source_and_license=PASS_WITH_RESTRICTIONS
supervised_claim_type_training_smoke_data_purpose=APPROVED_RESTRICTED
actual_training_execution=NOT_AUTHORIZED
blind_protocol_design=PASS_WITH_NOTES
blind_protocol_validator=CHANGES_REQUESTED_P1
blind_set_status=AWAITING_NON_DEVELOPER_BLIND_SET
blind_set_commitment=NONE
overall=CHANGES_REQUESTED
```

## 负向探针

```text
nested_blind_payload=INCORRECTLY_PASSED
template_recipe_top_level=INCORRECTLY_PASSED
premature_input_release=INCORRECTLY_PASSED
missing_freeze_contract=INCORRECTLY_PASSED
missing_release_sequence=INCORRECTLY_PASSED
missing_early_stopping_and_prompt_revision_bans=INCORRECTLY_PASSED
negative_probe_rejections=0/6
```

## 自动化

```text
focused_pytest=3 passed in 0.09s
ruff_check=All checks passed
ruff_format=3 files already formatted
ledger_records=12
ledger_total_units=1395
ledger_summary=current
git_diff_check=passed
git_lfs_fsck=OK
full_pytest=859 passed, 35 failed, 1 xfailed in 72.59s
full_pytest_note=local environment did not reproduce B 894/1; failures outside claim-type diff
```
