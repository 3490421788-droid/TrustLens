"""Verify complete frozen model snapshots before local inference."""

import json
from pathlib import Path

from src.kb.builder import sha256_file

LOCK_PATH = Path(__file__).parents[2] / "models" / "member-a-rag-models.lock.json"

_ERROR_PREFIXES = {
    "bge-m3": "BGE_MODEL",
    "bge-reranker-v2-m3": "RERANKER_MODEL",
    "qwen3.5-4b": "QWEN_MODEL",
    "siglip2-so400m-patch14-384": "SIGLIP_MODEL",
}


def _model_spec(model_name: str, lock_path: Path = LOCK_PATH) -> dict:
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    matches = [model for model in lock["models"] if model["name"] == model_name]
    if len(matches) != 1:
        raise ValueError(f"MODEL_LOCK_INVALID: {model_name}")
    return matches[0]


def verify_model_snapshot(
    model_path: Path,
    model_name: str,
    expected_revision: str | None = None,
    lock_path: Path = LOCK_PATH,
) -> None:
    spec = _model_spec(model_name, lock_path)
    prefix = _ERROR_PREFIXES[model_name]
    if expected_revision is not None and spec["revision"] != expected_revision:
        raise ValueError(f"{prefix}_REVISION_MISMATCH")

    entries = spec.get("files", [])
    expected_paths = [item["path"] for item in entries]
    if len(expected_paths) != len(set(expected_paths)):
        raise ValueError(f"{prefix}_MANIFEST_INVALID")

    for item in entries:
        relative = Path(item["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"{prefix}_MANIFEST_INVALID")
        path = model_path / relative
        if not path.is_file():
            raise ValueError(f"{prefix}_MISSING: {item['path']}")
        if path.stat().st_size != item["bytes"]:
            raise ValueError(f"{prefix}_SIZE_MISMATCH: {item['path']}")
        if sha256_file(path) != item["sha256"]:
            raise ValueError(f"{prefix}_HASH_MISMATCH: {item['path']}")

    actual_paths = {
        path.relative_to(model_path).as_posix()
        for path in model_path.rglob("*")
        if path.is_file() and ".cache" not in path.relative_to(model_path).parts
    }
    expected_set = set(expected_paths)
    if actual_paths != expected_set:
        unexpected = sorted(actual_paths - expected_set)
        missing = sorted(expected_set - actual_paths)
        detail = unexpected or missing
        raise ValueError(f"{prefix}_FILE_SET_MISMATCH: {detail}")


def model_download_patterns(model: dict) -> list[str]:
    return [item["path"] for item in model["files"]]
