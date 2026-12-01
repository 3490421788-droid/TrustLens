"""Invented packages only; standard-library tests need no model dependencies."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.server_dataset_tools import (
    SCHEMA,
    iter_samples,
    iter_usable_samples,
    validate_manifest,
)


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def sample(self, sid="demo:one", split="train", group=None, payload=None):
        payload = (sid + " 中文").encode() if payload is None else payload
        path = "assets/" + hashlib.sha256(payload).hexdigest() + ".txt"
        target = self.root / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(payload)
        return {
            "schema_version": SCHEMA,
            "sample_id": sid,
            "task": "claims",
            "split": split,
            "group_id": group or sid,
            "group_ids": [],
            "parent_ids": [],
            "assets": [
                {
                    "path": path,
                    "bytes": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                    "role": "input",
                    "media_type": "text/plain",
                    "decode_status": "utf8_verified",
                }
            ],
            "source": {
                "dataset": "invented",
                "original_id": sid,
                "origin": "<SOURCE_ROOT>/" + sid,
            },
            "labels": {
                "claim": {
                    "value": ["efficacy", "time_bound"],
                    "status": "weak",
                    "kind": "claim_type",
                    "evidence": [],
                }
            },
            "use": {
                "category": "pipeline_smoke",
                "allowed_tasks": ["claims"],
                "notes": [],
            },
            "admission": {"state": "synthetic", "basis": "invented"},
            "split_evidence": {"original_split": split, "frozen": True, "evidence": []},
            "restrictions": ["noncommercial", "externalaux_only"],
            "uses": ["internal"],
        }

    def write(self, rows, manifest="manifest.jsonl", root=None):
        path = (root or self.root) / manifest
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
            encoding="utf-8",
        )

    def report(self, rows):
        self.write(rows)
        return validate_manifest(self.root)

    def codes(self, report, kind="errors"):
        return {r["code"] for r in report[kind]}

    def test_complete_six_splits_and_metadata_preserved(self):
        rows = [
            self.sample("demo:" + split, split)
            for split in (
                "train",
                "validation",
                "test",
                "blind_test",
                "unsplit",
                "reference",
            )
        ]
        report = self.report(rows)
        self.assertTrue(report["valid"], report)
        self.assertEqual(report["samples"], 6)
        loaded = list(iter_samples(self.root, task="claims", split="train"))
        self.assertEqual(loaded[0].metadata, rows[0])
        self.assertEqual(loaded[0].metadata["labels"]["claim"]["status"], "weak")
        self.assertTrue(loaded[0].asset_paths[0].is_file())

    def test_master_and_standalone_package_roots(self):
        row = self.sample()
        child = self.root / "packages/train"
        (child / "assets").mkdir(parents=True)
        asset = row["assets"][0]
        (child / asset["path"]).write_bytes((self.root / asset["path"]).read_bytes())
        self.write([row], root=child)
        master = copy.deepcopy(row)
        master["assets"][0]["path"] = "packages/train/" + asset["path"]
        self.write([master], "master_index.jsonl")
        self.assertTrue(validate_manifest(child)["valid"])
        self.assertTrue(validate_manifest(self.root, "master_index.jsonl")["valid"])
        a = next(iter_samples(child, task="claims", split="train"))
        b = next(
            iter_samples(self.root, "master_index.jsonl", task="claims", split="train")
        )
        self.assertEqual(a.asset_paths, b.asset_paths)

    def test_missing(self):
        row = self.sample()
        (self.root / row["assets"][0]["path"]).unlink()
        self.assertIn("ASSET_MISSING", self.codes(self.report([row])))

    def test_hash_and_size(self):
        for field, value, code in (
            ("sha256", "0" * 64, "ASSET_SHA_MISMATCH"),
            ("bytes", 99, "ASSET_SIZE_MISMATCH"),
        ):
            with self.subTest(field=field):
                row = self.sample()
                row["assets"][0][field] = value
                self.assertIn(code, self.codes(self.report([row])))

    def test_path_escape(self):
        for path in (
            "../outside",
            "/etc/passwd",
            "C:/outside",
            "..\\outside",
            "a//b",
            "a/./b",
        ):
            with self.subTest(path=path):
                row = self.sample()
                row["assets"][0]["path"] = path
                self.assertIn("INVALID_RELATIVE_PATH", self.codes(self.report([row])))

    def test_schema_missing_duplicate_json_and_empty(self):
        row = self.sample()
        del row["labels"]
        self.assertIn("SCHEMA_REQUIRED_FIELDS", self.codes(self.report([row])))
        (self.root / "manifest.jsonl").write_text(
            '{"sample_id":"a","sample_id":"b"}\n', encoding="utf-8"
        )
        self.assertIn("DUPLICATE_JSON_KEY", self.codes(validate_manifest(self.root)))
        self.assertIn("EMPTY_MANIFEST", self.codes(self.report([])))

    def test_group_and_extra_group_leakage(self):
        a, b = self.sample(), self.sample("demo:two", "test")
        b["group_id"] = a["group_id"]
        self.assertIn("GROUP_SPLIT_LEAKAGE", self.codes(self.report([a, b])))
        b["group_id"] = "different"
        a["group_ids"] = b["group_ids"] = ["same-person"]
        self.assertIn("GROUP_SPLIT_LEAKAGE", self.codes(self.report([a, b])))

    def test_parent_leakage_and_unknown_parent(self):
        a, b = self.sample(), self.sample("demo:two", "validation")
        b["parent_ids"] = [a["sample_id"]]
        self.assertIn("GROUP_SPLIT_LEAKAGE", self.codes(self.report([a, b])))
        b["parent_ids"] = ["external:unknown"]
        report = self.report([a, b])
        self.assertTrue(report["valid"])
        self.assertIn("UNRESOLVED_PARENT", self.codes(report, "warnings"))

    def test_duplicate_input_across_split(self):
        a, b = (
            self.sample(payload=b"identical"),
            self.sample("demo:two", "blind_test", payload=b"identical"),
        )
        self.assertIn("INPUT_SHA_SPLIT_LEAKAGE", self.codes(self.report([a, b])))

    def test_aux_duplicates_and_unsplit_not_training(self):
        a, b = (
            self.sample(payload=b"annotation"),
            self.sample("demo:two", "test", payload=b"annotation"),
        )
        a["assets"][0]["role"] = b["assets"][0]["role"] = "annotation"
        report = self.report([a, b])
        self.assertTrue(report["valid"])
        self.assertIn("AUXILIARY_SHA_CROSS_SPLIT", self.codes(report, "warnings"))
        a["assets"][0]["role"] = b["assets"][0]["role"] = "input"
        b["split"] = "unsplit"
        self.assertTrue(self.report([a, b])["valid"])

    def test_quarantine_keeps_original_split(self):
        a, b = self.sample(), self.sample("demo:two", "test", group="demo:one")
        b["use"]["category"] = "quarantined"
        report = self.report([a, b])
        self.assertTrue(report["valid"])
        self.assertIn("GROUP_SPLIT_LEAKAGE", self.codes(report, "warnings"))
        loaded = list(iter_samples(self.root, task="claims", split="test"))
        self.assertEqual(loaded[0].metadata["split"], "test")
        self.assertEqual(loaded[0].metadata["use"]["category"], "quarantined")

    def test_cross_task_system_findings(self):
        a, b = (
            self.sample(payload=b"same"),
            self.sample("demo:two", "test", group="demo:one", payload=b"same"),
        )
        b["task"] = "other-task"
        report = self.report([a, b])
        self.assertTrue(report["valid"])
        codes = self.codes(report, "warnings")
        self.assertIn("SYSTEM_GROUP_CROSS_TASK_SPLIT", codes)
        self.assertIn("SYSTEM_INPUT_SHA_CROSS_TASK_SPLIT", codes)

    def test_lfs_pointer_never_ready(self):
        row = self.sample(
            payload=b"version https://git-lfs.github.com/spec/v1\noid sha256:"
            + b"0" * 64
        )
        row["assets"][0]["media_type"] = "image/png"
        self.assertIn("LFS_POINTER_NOT_IMAGE", self.codes(self.report([row])))
        row["assets"][0]["decode_status"] = "lfs_pointer"
        report = self.report([row])
        self.assertTrue(report["valid"])
        self.assertIn("LFS_POINTER_NOT_IMAGE", self.codes(report, "warnings"))

    def test_image_magic_and_unavailable_missing(self):
        row = self.sample(payload=b"not an image")
        row["assets"][0]["media_type"] = "image/jpeg"
        self.assertIn("IMAGE_MAGIC_MISMATCH", self.codes(self.report([row])))
        (self.root / row["assets"][0]["path"]).unlink()
        row["assets"][0]["not_available"] = True
        report = self.report([row])
        self.assertTrue(report["valid"])
        self.assertIn("ASSET_MISSING", self.codes(report, "warnings"))

    def test_duplicate_id(self):
        row = self.sample()
        self.assertIn("DUPLICATE_SAMPLE_ID", self.codes(self.report([row, row])))

    def test_cross_task_parent_and_quarantined_empty(self):
        a, b = self.sample(), self.sample("demo:two", "test")
        b["task"] = "other-task"
        b["parent_ids"] = [a["sample_id"]]
        report = self.report([a, b])
        self.assertTrue(report["valid"])
        self.assertIn("SYSTEM_GROUP_CROSS_TASK_SPLIT", self.codes(report, "warnings"))
        self.assertNotIn("UNRESOLVED_PARENT", self.codes(report, "warnings"))
        b["use"]["category"] = "quarantined"
        b["assets"] = []
        b["ready"] = False
        report = self.report([b])
        self.assertTrue(report["valid"])
        self.assertIn("ASSETS_EMPTY_NOT_READY", self.codes(report, "warnings"))

    def test_explicit_usable_selector_excludes_missing_quarantine(self):
        good, missing, quarantine = (
            self.sample(),
            self.sample("demo:missing"),
            self.sample("demo:quarantine"),
        )
        (self.root / missing["assets"][0]["path"]).unlink()
        missing["assets"][0]["not_available"] = True
        quarantine["use"]["category"] = "quarantined"
        self.write([good, missing, quarantine])
        inventory = list(iter_samples(self.root, task="claims", split="train"))
        usable = list(
            iter_usable_samples(
                self.root,
                task="claims",
                split="train",
                use_categories={"pipeline_smoke"},
            )
        )
        self.assertEqual(len(inventory), 3)
        self.assertEqual([s.metadata["sample_id"] for s in usable], [good["sample_id"]])
        self.assertEqual(usable[0].metadata["labels"]["claim"]["status"], "weak")
        self.assertEqual(
            usable[0].input_paths[0].read_bytes(),
            (self.root / good["assets"][0]["path"]).read_bytes(),
        )

    def test_avif_heic_magic_and_empty_reference(self):
        for brand, media in (
            (b"avif", "image/avif"),
            (b"heic", "image/heic"),
            (b"mif1", "image/heif"),
        ):
            with self.subTest(brand=brand):
                row = self.sample(
                    payload=b"\x00\x00\x00\x18ftyp" + brand + b"\x00" * 4 + brand
                )
                row["assets"][0]["media_type"] = media
                self.assertTrue(self.report([row])["valid"])
        row = self.sample(split="reference")
        row["assets"] = []
        row["ready"] = False
        row["use"]["category"] = "reference"
        self.assertTrue(self.report([row])["valid"])

    def test_cli_exit_and_list(self):
        self.write([self.sample()])
        cmd = [sys.executable, "-m", "scripts.server_dataset_tools"]
        result = subprocess.run(
            cmd + ["validate", "--root", str(self.root)],
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["valid"])
        result = subprocess.run(
            cmd
            + [
                "list",
                "--root",
                str(self.root),
                "--task",
                "claims",
                "--split",
                "train",
            ],
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["labels"]["claim"]["status"], "weak")


if __name__ == "__main__":
    unittest.main()
