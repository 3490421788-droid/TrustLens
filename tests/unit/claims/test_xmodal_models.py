import hashlib
import json
from pathlib import Path

import pytest

from src.claims.model_snapshot import verify_model_snapshot


def test_siglip_complete_snapshot_rejects_tamper_and_extra_file(tmp_path: Path) -> None:
    model_root = tmp_path / "siglip2-so400m-patch14-384"
    model_root.mkdir()
    config = model_root / "config.json"
    config.write_bytes(b'{"model_type":"siglip"}\n')
    digest = hashlib.sha256(config.read_bytes()).hexdigest()
    lock_path = tmp_path / "lock.json"
    lock_path.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "name": "siglip2-so400m-patch14-384",
                        "revision": "fixture-revision",
                        "files": [
                            {
                                "path": "config.json",
                                "bytes": config.stat().st_size,
                                "sha256": digest,
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
        newline="\n",
    )

    verify_model_snapshot(
        model_root,
        "siglip2-so400m-patch14-384",
        expected_revision="fixture-revision",
        lock_path=lock_path,
    )
    config.write_bytes(b"tampered")
    with pytest.raises(ValueError, match="SIGLIP_MODEL_SIZE_MISMATCH"):
        verify_model_snapshot(
            model_root,
            "siglip2-so400m-patch14-384",
            expected_revision="fixture-revision",
            lock_path=lock_path,
        )
    config.write_bytes(b'{"model_type":"siglip"}\n')
    (model_root / "unexpected.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SIGLIP_MODEL_FILE_SET_MISMATCH"):
        verify_model_snapshot(
            model_root,
            "siglip2-so400m-patch14-384",
            expected_revision="fixture-revision",
            lock_path=lock_path,
        )
