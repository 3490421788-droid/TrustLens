import tempfile
import unittest
from pathlib import Path

from .build import SCHEMA, build, identity, quarantine_crosslinks


def row(sid, split, group, assets=None, parents=None, local=False):
    return {
        "schema_version": SCHEMA,
        "sample_id": sid,
        "task": "demo",
        "split": split,
        "group_id": group,
        "group_ids": [],
        "parent_ids": parents or [],
        "assets": assets or [],
        "source": {"dataset": "HDA_LOCAL_ONLY" if local else "synthetic"},
        "labels": {},
        "use": {"category": "reference", "notes": []},
        "split_evidence": {},
        "admission": {},
        "ready": False,
        "local_only": local,
    }


class BuildTests(unittest.TestCase):
    def test_transitive_parent_and_input_conflict_preserves_splits(self):
        a = {"role": "input", "sha256": "a" * 64}
        rows = [
            row("a", "train", "g1", [a]),
            row("b", "reference", "g2", parents=["a"]),
            row("c", "test", "g3", parents=["b"]),
        ]
        report = quarantine_crosslinks(rows)
        self.assertEqual(len(report["active_conflicts"]), 1)
        self.assertEqual([r["split"] for r in rows], ["train", "reference", "test"])
        self.assertTrue(all(r["use"]["category"] == "quarantined" for r in rows))
        rows = [row("a", "train", "g1", [a]), row("b", "validation", "g2", [a])]
        self.assertEqual(len(quarantine_crosslinks(rows)["active_conflicts"]), 1)

    def test_content_copy_local_only_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "original.txt"
            src.write_bytes(b"test")
            asset = {
                **identity(b"test"),
                "local_path": str(src),
                "role": "reference",
                "media_type": "text/plain",
                "decode_status": "not_applicable",
            }
            plan = {
                "samples": [
                    row("a", "reference", "g", [asset]),
                    row("local", "reference", "h", [asset], local=True),
                ]
            }
            output = root / "new"
            report = build(plan, output)
            self.assertEqual(report["shareable_samples"], 1)
            self.assertNotIn(b'"local"', (output / "master_index.jsonl").read_bytes())
            self.assertIn(b'"local"', (output / "local_only_index.jsonl").read_bytes())
            self.assertIn("local_path", plan["samples"][0]["assets"][0])
            with self.assertRaises(FileExistsError):
                build(plan, output)

    def test_wrong_identity_and_lfs_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "a.txt"
            src.write_bytes(b"actual")
            asset = {**identity(b"wrong"), "local_path": str(src), "role": "reference"}
            with self.assertRaises(ValueError):
                build(
                    {"samples": [row("a", "reference", "g", [asset])]}, root / "wrong"
                )
            data = b"version https://git-lfs.github.com/spec/v1\n"
            src.write_bytes(data)
            asset.update(identity(data))
            with self.assertRaises(ValueError):
                build(
                    {"samples": [row("a", "reference", "g", [asset])]}, root / "pointer"
                )

    def test_local_only_group_does_not_quarantine_shareable(self):
        rows = [row("a", "train", "g"), row("local", "test", "g", local=True)]
        self.assertFalse(quarantine_crosslinks(rows)["active_conflicts"])


if __name__ == "__main__":
    unittest.main()
