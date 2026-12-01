"""Materialize a reviewed private source plan; never infer labels or splits."""

import argparse
import collections
import copy
import csv
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "trustlens.server_dataset.sample.v1"
SPLITS = {"train", "validation", "test", "blind_test", "unsplit", "reference"}
ACTIVE = {"train", "validation", "test", "blind_test"}
FORBIDDEN_SUFFIXES = {".bin", ".pt", ".pth", ".ckpt", ".safetensors", ".zip"}


def encode(value):
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def jsonl(path, rows):
    with path.open("xb") as stream:
        for row in rows:
            stream.write(encode(row))


def quarantine_crosslinks(rows):
    """Preserve frozen split names; quarantine connected active split conflicts."""
    parent = {row["sample_id"]: row["sample_id"] for row in rows}
    index = {row["sample_id"]: row for row in rows}
    edges, unresolved = [], []

    def find(key):
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    def union(a, b, reason):
        parent[find(a)] = find(b)
        edges.append({"a": a, "b": b, "reason": reason})

    groups, hashes = {}, {}
    for row in rows:
        sid = row["sample_id"]
        if row.get("local_only"):
            continue
        for group in {row["group_id"], *row.get("group_ids", [])}:
            if group in groups:
                union(sid, groups[group], "group:" + group)
            else:
                groups[group] = sid
        for pid in row["parent_ids"]:
            if pid in index:
                union(sid, pid, "parent")
            else:
                unresolved.append({"sample_id": sid, "parent_id": pid})
        for asset in row["assets"]:
            if asset["role"] != "input" or asset.get("not_available"):
                continue
            sha = asset["sha256"]
            if sha in hashes:
                union(sid, hashes[sha], "input_sha256:" + sha)
            else:
                hashes[sha] = sid
    clusters = collections.defaultdict(list)
    for sid, value in index.items():
        clusters[find(sid)].append(value)
    conflicts = []
    for cluster in clusters.values():
        splits = {
            r["split"]
            for r in cluster
            if r["split"] in ACTIVE and not r.get("local_only")
        }
        if len(splits) > 1:
            ids = {r["sample_id"] for r in cluster}
            conflicts.append(
                {
                    "sample_ids": sorted(ids),
                    "splits": sorted(splits),
                    "edges": [e for e in edges if e["a"] in ids and e["b"] in ids],
                }
            )
            for row in cluster:
                row["ready"] = False
                row["use"]["category"] = "quarantined"
                row["use"].setdefault("notes", []).append(
                    "active split connected-component conflict; original split preserved"
                )
    return {
        "active_conflicts": conflicts,
        "unresolved_parents": unresolved,
        "edges": edges,
    }


def build(plan, output):
    output = Path(output)
    if output.exists():
        raise FileExistsError("refuse to overwrite dataset output")
    rows = [copy.deepcopy(row) for row in plan["samples"]]
    ids = [row["sample_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate sample_id")
    for row in rows:
        if row["schema_version"] != SCHEMA or row["split"] not in SPLITS:
            raise ValueError("sample schema/split invalid")
        for key in (
            "group_id",
            "task",
            "source",
            "labels",
            "use",
            "split_evidence",
            "admission",
            "parent_ids",
        ):
            if key not in row:
                raise ValueError("missing sample field: " + key)
        if not row["assets"] and row["use"]["category"] not in {
            "quarantined",
            "reference",
        }:
            raise ValueError("usable sample must have assets")
    leakage = quarantine_crosslinks(rows)
    output.mkdir(parents=False, exist_ok=False)
    copied, missing, buckets = {}, [], collections.defaultdict(list)
    for ordinal, row in enumerate(rows, 1):
        bucket = (
            (
                "local_only/hda"
                if row["source"]["dataset"].startswith("HDA_")
                else "local_only/private_sources"
            )
            if row.get("local_only")
            else "packages/" + row["split"]
        )
        package = output / bucket
        package.mkdir(parents=True, exist_ok=True)
        for asset in row["assets"]:
            local = asset.pop("local_path", None)
            if asset.get("not_available"):
                row["ready"] = False
                row["use"]["category"] = "quarantined"
                asset["path"] = "unavailable/" + asset["sha256"]
                missing.append({"sample_id": row["sample_id"], "asset": asset})
                continue
            source = Path(local)
            if source.suffix.lower() in FORBIDDEN_SUFFIXES:
                raise ValueError("model/checkpoint/archive payload forbidden in assets")
            raw = source.read_bytes()
            if raw.startswith(b"version https://git-lfs.github.com/spec/v1"):
                raise ValueError("LFS pointer is not a materialized asset")
            if identity(raw) != {key: asset[key] for key in ("bytes", "sha256")}:
                raise ValueError("source bytes changed or identity mismatch")
            ext = asset.pop("extension", source.suffix.lower())
            if not re.fullmatch(r"\.[a-z0-9]{1,10}", ext):
                raise ValueError("unsafe asset suffix")
            relative = "assets/" + asset["sha256"][:2] + "/" + asset["sha256"] + ext
            target = package / relative
            if (bucket, relative) not in copied:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(raw)
                if identity(target.read_bytes()) != identity(raw):
                    raise ValueError("copy readback mismatch")
                copied[(bucket, relative)] = identity(raw)
            asset["path"] = relative
        row["package"] = bucket
        buckets[bucket].append(row)
        if ordinal % 500 == 0:
            print(json.dumps({"samples_materialized": ordinal}), flush=True)
    master, local_master = [], []
    for bucket, samples in sorted(buckets.items()):
        package = output / bucket
        jsonl(package / "manifest.jsonl", samples)
        tasks = collections.defaultdict(list)
        for row in samples:
            tasks[row["task"]].append(row)
            mapped = copy.deepcopy(row)
            for asset in mapped["assets"]:
                asset["path"] = bucket + "/" + asset["path"]
            (local_master if row.get("local_only") else master).append(mapped)
        for task, values in sorted(tasks.items()):
            if not re.fullmatch(r"[a-z0-9_]+", task):
                raise ValueError("unsafe task name")
            taskdir = package / "tasks"
            taskdir.mkdir(exist_ok=True)
            jsonl(taskdir / (task + ".jsonl"), values)
        with (package / "index.csv").open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(
                stream,
                fieldnames=[
                    "sample_id",
                    "task",
                    "split",
                    "group_id",
                    "ready",
                    "use_category",
                    "labels_json",
                    "assets_json",
                ],
            )
            writer.writeheader()
            for row in samples:
                writer.writerow(
                    {
                        **{
                            key: row[key]
                            for key in (
                                "sample_id",
                                "task",
                                "split",
                                "group_id",
                                "ready",
                            )
                        },
                        "use_category": row["use"]["category"],
                        "labels_json": json.dumps(row["labels"], ensure_ascii=False),
                        "assets_json": json.dumps(row["assets"], ensure_ascii=False),
                    }
                )
    jsonl(output / "master_index.jsonl", master)
    jsonl(output / "local_only_index.jsonl", local_master)
    report = {
        "schema_version": SCHEMA,
        "samples": len(rows),
        "shareable_samples": len(master),
        "local_only_samples": len(local_master),
        "by_split": dict(collections.Counter(r["split"] for r in rows)),
        "by_task": dict(collections.Counter(r["task"] for r in rows)),
        "by_use": dict(collections.Counter(r["use"]["category"] for r in rows)),
        "unique_copied_assets": len(copied),
        "copied_asset_bytes": sum(v["bytes"] for v in copied.values()),
        "missing_assets": missing,
        "leakage": leakage,
        "no_training_performed": True,
        "frozen_sources_modified": False,
        "source_issues": plan.get("source_issues", []),
        "blind_test_status": plan.get("blind_test_status"),
        "absent_external_datasets": plan.get("absent_external_datasets", []),
    }
    (output / "quality_report.json").write_bytes(encode(report))
    (output / "inventory_summary.json").write_bytes(
        encode(
            {k: v for k, v in report.items() if k not in {"leakage", "missing_assets"}}
        )
    )
    return report


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    result = build(json.loads(args.plan.read_bytes()), args.output)
    print(
        json.dumps(
            {k: v for k, v in result.items() if k not in {"leakage", "missing_assets"}},
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
