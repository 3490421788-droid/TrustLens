# Server dataset materializer

Build a reviewed source plan into portable manifests and content-addressed assets. The builder only copies bytes and preserves evidence; it does not run models, train, infer truth labels, or choose new evaluation splits.

```sh
python -m scripts.server_dataset_pack.build --plan PRIVATE_PLAN.json --output NEW_PACKAGE_ROOT
python -m unittest scripts.server_dataset_pack.test_build
```

The destination must not exist. Source plans and generated packages are private and must stay outside Git/Git LFS. Each sample follows `trustlens.server_dataset.sample.v1`: `sample_id`, `task`, `split`, `group_id`, optional `group_ids`, `parent_ids`, `assets`, `source`, `labels`, `use`, `split_evidence`, `admission`, and `ready`. Every asset declares `local_path` in the private plan, original `bytes`, lowercase SHA-256, `role`, `media_type`, and `decode_status`. `local_path` is removed from generated manifests; optional `not_available:true` preserves a missing asset without inventing bytes.

Outputs include `master_index.jsonl`, `packages/<split>/manifest.jsonl`, per-task JSONL, CSV indexes, and quality/inventory summaries. Paths are relative POSIX paths. Standalone manifests resolve against their own package root; the master index prefixes each package directory. Normalized Case documents must use their standalone package root for image and annotation paths. Preserve original Case documents as reference assets.

Connected groups, parent relationships, and identical input bytes spanning active train/validation/test/blind_test splits are quarantined; original split names remain intact. Reference and unsplit records do not create an evaluation split. Quarantine affects usability, not source admission or truth labels. A near-duplicate image review remains a separate required verification step. The builder validates exact byte identities before and after copying and rejects LFS pointer payloads, model checkpoints, and ZIP assets.

`local_only:true` samples are excluded from the shareable master. HDA sources go to `local_only/hda`; other restricted source references go to `local_only/private_sources`. Package these folders separately for owner-local migration only. They must never be added to the shareable ZIP. License/use restrictions stay authoritative even when files are readable.

The independent standard-library consumer in `scripts/server_dataset_tools.py` is maintained on its own product branch. Run its `validate` command against the master and every standalone package. `iter_samples` audits all rows; `iter_usable_samples` requires explicit task, split, and allowed use categories. Readability does not authorize training or promote weak/indeterminate/proposed labels into factual ground truth. Verify copied images with a decoder, Case path closure, source inventory dispositions, and archive member hashes before handoff.
