"""Candidate MacBERT backend for the restricted claim-type runtime smoke.

This module is intentionally disabled until a separately reviewed activation
registry SHA is frozen below.  Its only public execution entrypoint validates
the exact proposal, activation, data and model identities before importing the
runtime or loading model bytes.
"""

from __future__ import annotations

import hashlib
import io
import json
import random
import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

from scripts.validate_claim_training_model_snapshot import (
    load_lock,
)

__all__ = [
    "MacBertBackendError",
    "execute_activated_two_sample_smoke",
    "load_frozen_examples",
    "select_reviewed_examples",
]

LABELS = ("efficacy", "absolute", "time_bound", "medical", "endorsement")
DATASET_SHA256 = "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140"
DATA_REVIEW_SHA = "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5"
DATASET_VERSION = "claim_type_development_pipeline_smoke_2026-09-15_v3"
PROPOSAL_SHA256 = "26be6b6e18fd8567665d0c46e6828c3100e93f8e983b6ab7592b2c9f9e85b4d4"
MODEL_LOCK_SHA256 = "22054c7b26b51cf5132243dfbcee162b77c165c7504aa223bc80239b103d8c9c"
MODEL_LICENSE_REVIEW_SHA = "f339bf4c1de931a64829eb8fd83bb4aeda652850"
MODEL_REVISION = "a986e004d2a7f2a1c2f5a3edef4e20604a974ed1"
A_PROPOSAL_REVIEW_SHA = "a2acd2ff4d7e64eae79463a44b8fbe94eae90872"
FROZEN_ACTIVATION_SHA256: str | None = None
SHA256 = re.compile(r"[0-9a-f]{64}")
GIT_SHA = re.compile(r"[0-9a-f]{40}")
SELECTORS = (
    (
        "claim_type_draft_01_05",
        "469242bf2ac0f61c58567b4de83bc885eb7f62d5cad006d043def3f6f93191bf",
    ),
    (
        "claim_type_draft_02_06",
        "46320523aeb61d13050c63922c92a86744c76e8c143df03eec61026399aa48a0",
    ),
)
RUNTIME = {
    "backend": "macbert_multi_label_one_step",
    "device": "cuda",
    "optimizer_steps": 1,
    "seed": 20260915,
    "max_length": 128,
    "learning_rate": 0.00002,
    "formal_metrics_enabled": False,
    "checkpoint_publication_enabled": False,
}
ROW_FIELDS = {
    "sample_id",
    "group_id",
    "text",
    "text_sha256",
    "target",
    "proposed_labels",
    "approved_labels",
    "review_status",
    "created_by_role",
    "reviewed_by_role",
    "approved_at",
    "dataset_version",
    "dataset_role",
    "development_partition",
    "split_proposal",
    "split_frozen",
    "template_family_id",
    "source",
    "license_or_permission",
    "training_authorized",
    "factual_truth_label",
}
SOURCE_FIELDS = {
    "source_type",
    "generation_tool",
    "exact_model_id",
    "exact_model_id_status",
    "recipe_version",
    "external_text_copied",
    "human_responsibility",
}
PERMISSION_FIELDS = {
    "status",
    "basis",
    "allowed_uses",
    "public_redistribution",
    "synthetic_disclosure_required",
}


class MacBertBackendError(RuntimeError):
    """The candidate backend or its frozen input violated the contract."""


@dataclass(frozen=True)
class ClaimTypeExample:
    """One reviewed development example held only in process memory."""

    sample_id: str
    text: str
    text_sha256: str
    labels: tuple[float, ...]


@dataclass(frozen=True)
class OwnedModelBytes:
    """Exact locked model members retained as immutable process-owned bytes."""

    files: Mapping[str, bytes]
    lock_sha256: str


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _read_frozen_json(path: Path, expected_sha256: str, label: str) -> dict[str, Any]:
    if _is_link_or_reparse(path) or not path.is_file():
        raise MacBertBackendError(f"{label}_NOT_REGULAR_FILE")
    payload = path.read_bytes()
    if _sha256(payload) != expected_sha256:
        raise MacBertBackendError(f"{label}_SHA256_MISMATCH")
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MacBertBackendError(f"{label}_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise MacBertBackendError(f"{label}_NOT_UTF8_LF")
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MacBertBackendError(f"{label}_INVALID_JSON") from exc
    if not isinstance(value, dict):
        raise MacBertBackendError(f"{label}_NOT_OBJECT")
    return value


def _proposal_expected() -> dict[str, Any]:
    return {
        "schema_version": "claim_type_two_sample_runtime_smoke_request_v1",
        "task_id": "B-TRAIN-60",
        "status": "PROPOSED_A_REVIEW_REQUIRED",
        "purpose": "supervised_claim_type_training_smoke",
        "data": {
            "dataset_role": "development_pipeline_smoke",
            "sha256": DATASET_SHA256,
            "review_sha": DATA_REVIEW_SHA,
        },
        "model": {
            "name": "hfl/chinese-macbert-base",
            "revision": MODEL_REVISION,
            "lock_sha256": MODEL_LOCK_SHA256,
            "license_review_sha": MODEL_LICENSE_REVIEW_SHA,
        },
        "selected_samples": [
            {"sample_id": sample_id, "text_sha256": digest}
            for sample_id, digest in SELECTORS
        ],
        "runtime": RUNTIME,
        "authorization": {
            "execution_authorized": False,
            "execution_activation_review_sha": None,
        },
    }


def _validate_activation(value: dict[str, Any]) -> None:
    fields = {
        "schema_version",
        "task_id",
        "status",
        "purpose",
        "backend_product_sha",
        "proposal_sha256",
        "proposal_review_sha",
        "backend_review_sha",
        "execution_activation_review_sha",
        "data",
        "model",
        "selected_samples",
        "runtime",
        "execution_authorized",
    }
    if set(value) != fields:
        raise MacBertBackendError("ACTIVATION_FIELDS_MISMATCH")
    if (
        value["schema_version"] != "claim_type_two_sample_execution_activation_v1"
        or value["task_id"] != "B-TRAIN-60"
        or value["status"] != "APPROVED_RESTRICTED_EXECUTION"
        or value["purpose"] != "supervised_claim_type_training_smoke"
        or value["proposal_sha256"] != PROPOSAL_SHA256
        or value["proposal_review_sha"] != A_PROPOSAL_REVIEW_SHA
        or value["execution_authorized"] is not True
    ):
        raise MacBertBackendError("ACTIVATION_SCOPE_NOT_APPROVED")
    for field in (
        "backend_product_sha",
        "backend_review_sha",
        "execution_activation_review_sha",
    ):
        if not isinstance(value[field], str) or GIT_SHA.fullmatch(value[field]) is None:
            raise MacBertBackendError(f"ACTIVATION_{field.upper()}_INVALID")
    expected_data = {
        "dataset_role": "development_pipeline_smoke",
        "sha256": DATASET_SHA256,
        "review_sha": DATA_REVIEW_SHA,
    }
    expected_model = {
        "name": "hfl/chinese-macbert-base",
        "revision": MODEL_REVISION,
        "lock_sha256": MODEL_LOCK_SHA256,
        "license_review_sha": MODEL_LICENSE_REVIEW_SHA,
    }
    expected_samples = [
        {"sample_id": sample_id, "text_sha256": digest}
        for sample_id, digest in SELECTORS
    ]
    if value["data"] != expected_data:
        raise MacBertBackendError("ACTIVATION_DATA_MISMATCH")
    if value["model"] != expected_model:
        raise MacBertBackendError("ACTIVATION_MODEL_MISMATCH")
    if value["selected_samples"] != expected_samples:
        raise MacBertBackendError("ACTIVATION_SAMPLE_SET_MISMATCH")
    if value["runtime"] != RUNTIME:
        raise MacBertBackendError("ACTIVATION_RUNTIME_MISMATCH")


def _load_authorization(proposal_path: Path, activation_path: Path) -> None:
    if FROZEN_ACTIVATION_SHA256 is None:
        raise MacBertBackendError("EXECUTION_ACTIVATION_NOT_FROZEN")
    if SHA256.fullmatch(FROZEN_ACTIVATION_SHA256) is None:
        raise MacBertBackendError("FROZEN_ACTIVATION_SHA256_INVALID")
    proposal = _read_frozen_json(proposal_path, PROPOSAL_SHA256, "PROPOSAL")
    if proposal != _proposal_expected():
        raise MacBertBackendError("PROPOSAL_CONTENT_MISMATCH")
    activation = _read_frozen_json(
        activation_path, FROZEN_ACTIVATION_SHA256, "ACTIVATION"
    )
    _validate_activation(activation)


def _read_json_lines(payload: bytes) -> list[dict[str, Any]]:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MacBertBackendError("DATA_NOT_UTF8") from exc
    if "\r" in text or not text.endswith("\n"):
        raise MacBertBackendError("DATA_NOT_UTF8_LF")
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise MacBertBackendError(f"DATA_JSON_INVALID:{line_number}") from exc
        if not isinstance(row, dict) or set(row) != ROW_FIELDS:
            raise MacBertBackendError(f"DATA_FIELDS_MISMATCH:{line_number}")
        rows.append(row)
    if len(rows) != 60:
        raise MacBertBackendError("DATA_SAMPLE_COUNT_MISMATCH")
    return rows


def select_reviewed_examples(
    payload: bytes,
    selectors: tuple[tuple[str, str], ...],
    *,
    expected_sha256: str = DATASET_SHA256,
    data_review_sha: str = DATA_REVIEW_SHA,
) -> tuple[ClaimTypeExample, ...]:
    """Validate frozen v3 bytes and return the exact selected examples.

    ``proposed_labels`` are consumed only because the exact dataset SHA is bound
    to A's content-level PASS.  The source file remains honestly marked draft;
    this function does not rewrite it or grant execution permission.
    """

    if expected_sha256 != DATASET_SHA256 or _sha256(payload) != DATASET_SHA256:
        raise MacBertBackendError("DATA_SHA256_NOT_APPROVED")
    if data_review_sha != DATA_REVIEW_SHA:
        raise MacBertBackendError("DATA_REVIEW_SHA_NOT_APPROVED")
    if len(selectors) != 2 or len(set(selectors)) != 2:
        raise MacBertBackendError("TWO_SAMPLE_SET_INVALID")

    rows = _read_json_lines(payload)
    by_id: dict[str, dict[str, Any]] = {}
    for index, row in enumerate(rows, start=1):
        sample_id = row["sample_id"]
        text = row["text"]
        text_sha256 = row["text_sha256"]
        proposed_labels = row["proposed_labels"]
        if (
            not isinstance(sample_id, str)
            or sample_id in by_id
            or not isinstance(text, str)
            or not isinstance(text_sha256, str)
            or _sha256(text.encode("utf-8")) != text_sha256
        ):
            raise MacBertBackendError(f"DATA_ROW_IDENTITY_INVALID:{index}")
        if (
            row["dataset_version"] != DATASET_VERSION
            or row["dataset_role"] != "development_pipeline_smoke"
            or row["development_partition"] != "development"
            or row["approved_labels"] is not None
            or row["review_status"] != "draft"
            or row["training_authorized"] is not False
            or row["split_proposal"] is not None
            or row["split_frozen"] is not False
            or row["factual_truth_label"] is not None
        ):
            raise MacBertBackendError(f"DATA_SCOPE_INVALID:{index}")
        target = row["target"]
        source = row["source"]
        permission = row["license_or_permission"]
        if (
            not isinstance(target, dict)
            or set(target) != {"start", "end"}
            or type(target["start"]) is not int
            or type(target["end"]) is not int
            or target != {"start": 0, "end": len(text)}
        ):
            raise MacBertBackendError(f"DATA_TARGET_INVALID:{index}")
        if not isinstance(source, dict) or set(source) != SOURCE_FIELDS:
            raise MacBertBackendError(f"DATA_SOURCE_INVALID:{index}")
        if not isinstance(permission, dict) or set(permission) != PERMISSION_FIELDS:
            raise MacBertBackendError(f"DATA_PERMISSION_INVALID:{index}")
        allowed_uses = permission["allowed_uses"]
        if (
            source["source_type"] != "team_created_ai_assisted_synthetic_text"
            or source["external_text_copied"] is not False
            or not isinstance(allowed_uses, list)
            or "internal_supervised_training_pipeline_smoke_after_independent_approval"
            not in allowed_uses
            or permission["public_redistribution"] is not False
        ):
            raise MacBertBackendError(f"DATA_PERMISSION_SCOPE_INVALID:{index}")
        if (
            not isinstance(proposed_labels, list)
            or len(proposed_labels) != len(set(proposed_labels))
            or any(label not in LABELS for label in proposed_labels)
        ):
            raise MacBertBackendError(f"DATA_LABELS_INVALID:{index}")
        by_id[sample_id] = row

    result: list[ClaimTypeExample] = []
    for sample_id, text_sha256 in selectors:
        row = by_id.get(sample_id)
        if row is None or row["text_sha256"] != text_sha256:
            raise MacBertBackendError("SELECTED_SAMPLE_IDENTITY_MISMATCH")
        label_set = set(row["proposed_labels"])
        result.append(
            ClaimTypeExample(
                sample_id=sample_id,
                text=row["text"],
                text_sha256=text_sha256,
                labels=tuple(float(label in label_set) for label in LABELS),
            )
        )
    if result[0].labels == result[1].labels:
        raise MacBertBackendError("TWO_SAMPLE_LABEL_VECTORS_IDENTICAL")
    return tuple(result)


def load_frozen_examples(
    data_path: Path, selectors: tuple[tuple[str, str], ...]
) -> tuple[ClaimTypeExample, ...]:
    """Read a regular frozen data file once, then validate its owned bytes."""

    if data_path.is_symlink() or not data_path.is_file():
        raise MacBertBackendError("DATA_NOT_REGULAR_FILE")
    return select_reviewed_examples(data_path.read_bytes(), selectors)


def _is_link_or_reparse(path: Path) -> bool:
    try:
        metadata = path.lstat()
    except OSError:
        return False
    return path.is_symlink() or bool(
        getattr(metadata, "st_file_attributes", 0)
        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    )


def _read_model_member(path: Path) -> bytes:
    return path.read_bytes()


def _load_owned_model_bytes(model_root: Path, lock_path: Path) -> OwnedModelBytes:
    """Read every locked member once and retain only verified immutable bytes."""

    if _is_link_or_reparse(model_root) or not model_root.is_dir():
        raise MacBertBackendError("MODEL_ROOT_INVALID")
    lock, lock_bytes = load_lock(lock_path, expected_sha256=MODEL_LOCK_SHA256)
    rows = lock.get("files", []) + lock.get("source_evidence", [])
    if not isinstance(rows, list) or not rows:
        raise MacBertBackendError("MODEL_LOCK_MEMBERS_INVALID")
    expected: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("path"), str):
            raise MacBertBackendError("MODEL_LOCK_MEMBER_INVALID")
        expected[row["path"]] = row
    actual: dict[str, Path] = {}
    for path in model_root.rglob("*"):
        if _is_link_or_reparse(path):
            raise MacBertBackendError("MODEL_MEMBER_REPARSE_FORBIDDEN")
        if path.is_file():
            actual[path.relative_to(model_root).as_posix()] = path
    if set(actual) != set(expected):
        raise MacBertBackendError("MODEL_MEMBER_SET_MISMATCH")

    owned: dict[str, bytes] = {}
    for relative, row in expected.items():
        path = actual[relative]
        payload = _read_model_member(path)
        if len(payload) != row.get("bytes") or _sha256(payload) != row.get("sha256"):
            raise MacBertBackendError(f"MODEL_MEMBER_BYTES_MISMATCH:{relative}")
        owned[relative] = payload
    required = {
        "config.json",
        "pytorch_model.bin",
        "special_tokens_map.json",
        "tokenizer.json",
    }
    if not required <= set(owned):
        raise MacBertBackendError("MODEL_RUNTIME_MEMBERS_MISSING")
    return OwnedModelBytes(
        files=MappingProxyType(owned),
        lock_sha256=_sha256(lock_bytes),
    )


def _load_runtime_dependencies() -> tuple[Any, Any, Any, Any, Any]:
    try:
        import torch
        from tokenizers import Tokenizer
        from transformers import (
            AutoConfig,
            AutoModelForSequenceClassification,
            PreTrainedTokenizerFast,
        )
    except (ImportError, OSError) as exc:
        raise MacBertBackendError("RUNTIME_DEPENDENCY_UNAVAILABLE") from exc
    return (
        torch,
        Tokenizer,
        PreTrainedTokenizerFast,
        AutoConfig,
        AutoModelForSequenceClassification,
    )


def execute_activated_two_sample_smoke(
    proposal_path: Path,
    activation_path: Path,
    data_path: Path,
    owned_model_root: Path,
    lock_path: Path,
) -> dict[str, object]:
    """Execute the exact activated two-sample smoke, or fail before model access.

    The frozen activation SHA is deliberately ``None`` in this reviewed backend
    candidate.  A later, separate product commit may set it only to the exact
    registry bytes approved by A.  Until then every call fails before proposal,
    data, model or dependency access.
    """

    _load_authorization(proposal_path, activation_path)
    examples = load_frozen_examples(data_path, SELECTORS)
    owned_model = _load_owned_model_bytes(owned_model_root, lock_path)
    (
        torch,
        Tokenizer,
        PreTrainedTokenizerFast,
        AutoConfig,
        AutoModelForSequenceClassification,
    ) = _load_runtime_dependencies()
    if not torch.cuda.is_available():
        raise MacBertBackendError("CUDA_REQUIRED")

    seed = RUNTIME["seed"]
    device = RUNTIME["device"]
    max_length = RUNTIME["max_length"]
    learning_rate = RUNTIME["learning_rate"]
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    try:
        tokenizer_core = Tokenizer.from_str(
            owned_model.files["tokenizer.json"].decode("utf-8")
        )
        special_tokens = json.loads(
            owned_model.files["special_tokens_map.json"].decode("utf-8")
        )
        config_payload = json.loads(owned_model.files["config.json"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError) as exc:
        raise MacBertBackendError("OWNED_MODEL_METADATA_INVALID") from exc
    if not isinstance(special_tokens, dict) or not isinstance(config_payload, dict):
        raise MacBertBackendError("OWNED_MODEL_METADATA_INVALID")
    model_type = config_payload.pop("model_type", None)
    if model_type != "bert":
        raise MacBertBackendError("OWNED_MODEL_TYPE_INVALID")
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=tokenizer_core,
        **special_tokens,
    )
    config = AutoConfig.for_model(model_type, **config_payload)
    config.num_labels = len(LABELS)
    config.id2label = {index: label for index, label in enumerate(LABELS)}
    config.label2id = {label: index for index, label in enumerate(LABELS)}
    config.problem_type = "multi_label_classification"
    model = AutoModelForSequenceClassification.from_config(config)
    try:
        state_dict = torch.load(
            io.BytesIO(owned_model.files["pytorch_model.bin"]),
            map_location="cpu",
            weights_only=True,
        )
    except Exception as exc:
        raise MacBertBackendError("OWNED_MODEL_WEIGHTS_INVALID") from exc
    if not isinstance(state_dict, dict):
        raise MacBertBackendError("OWNED_MODEL_STATE_DICT_INVALID")
    incompatible = model.load_state_dict(state_dict, strict=False)
    expected_missing = {
        "bert.pooler.dense.bias",
        "bert.pooler.dense.weight",
        "classifier.bias",
        "classifier.weight",
    }
    if set(incompatible.missing_keys) != expected_missing or any(
        not key.startswith("cls.") for key in incompatible.unexpected_keys
    ):
        raise MacBertBackendError("OWNED_MODEL_STATE_DICT_MISMATCH")
    model = model.to(device)
    model.train()
    encoded = tokenizer(
        [example.text for example in examples],
        padding=True,
        truncation=True,
        max_length=max_length,
        return_tensors="pt",
    )
    batch = {key: value.to(device) for key, value in encoded.items()}
    batch["labels"] = torch.tensor(
        [example.labels for example in examples], dtype=torch.float32, device=device
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
    optimizer.zero_grad(set_to_none=True)
    outputs = model(**batch)
    loss = outputs.loss
    if loss is None or not torch.isfinite(loss).item():
        raise MacBertBackendError("NON_FINITE_TRAINING_LOSS")
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize()
    return {
        "backend": "macbert_multi_label_one_step",
        "formal_metrics": False,
        "optimizer_steps": 1,
        "sample_count": 2,
        "sample_ids": [example.sample_id for example in examples],
        "seed": seed,
        "diagnostic_training_loss": float(loss.detach().cpu().item()),
    }
