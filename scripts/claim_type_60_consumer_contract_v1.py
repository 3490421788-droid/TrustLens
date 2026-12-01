"""Data-only C contract. Pure consistency checks never grant execution."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import claim_type_60_execution_gate_v1 as gate
from . import claim_type_60_label_use_core_v1 as core

R1_PRODUCT_SHA = "86393dbf3df72bf13d2c63dcc685b93027d67c53"
R1_PASS_REVIEW = (
    "4f711e793f4b3e301a8c3326f7467296d566b33a",
    "docs/reviews/a-claim60-stage-r1-product-review-2026-10-01.md",
    11517,
    "f9738f833ad2c2b86aa581c9b89c97789ee58ce061c0ee3b8cb7cee0d57962d6",
)
RECORD_RAW_ANCHOR = gate.RECORD_RAW_ANCHOR
EXECUTION_APPROVAL_ANCHOR = gate.EXECUTION_APPROVAL_ANCHOR
SOURCE_IDENTITY = (
    94573,
    "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140",
)
PUBLIC_IDENTITIES = {
    "configs/data/claim_type_60_label_use_record_v1.schema.json": (
        8909,
        "115aeb4647799ae39783a312e876913707e053e3c852ce2a080f3dc6e968346c",
    ),
    "configs/data/claim_type_60_label_use_record_v1.candidate.json": (
        2309,
        "a2be3e2c46457dea65bc78ea9e06955da99b3961ec6e971844ca6cd6a0ae5622",
    ),
    "scripts/claim_type_60_label_use_core_v1.py": (
        25594,
        "b140a770ef2d029c6db6f3a5750d95e6e1c992074573b9de93c521c6bee23b71",
    ),
    "scripts/build_claim_type_60_label_use_record_v1.py": (
        1245,
        "9e2af1cac7ac25864aa772c71e23874c06f40b1d968dfababb420561b7bcc91b",
    ),
    "scripts/validate_claim_type_60_label_use_candidate_v1.py": (
        5763,
        "d044b090685056d959b2cf02afc1be4c73bb79cc64a237013a91f696060f9c1e",
    ),
}
REVIEWS = {
    "content": core.CONTENT_REVIEW,
    "label_use": core.USE_REVIEW,
    "scope": core.SCOPE_REVIEW,
    "r1_pass": R1_PASS_REVIEW,
}


@dataclass(frozen=True, slots=True)
class SelectedExample:
    """Immutable memory-only values. Text is deliberately omitted from repr."""

    ordinal: int
    sample_id: str
    text: str = field(repr=False)
    text_sha256: str
    target: tuple[int, int]
    proposed_labels: tuple[str, ...]
    label_vector: tuple[int, ...]
    row_identity_sha256: str


def _check_bytes(raw, identity, code, path):
    if identity is None:
        core.fail("CLAIM60_RECORD_ANCHOR_NOT_FIXED")
    if type(identity) is not tuple or len(identity) != 2:
        core.fail("CLAIM60_IDENTITY_TYPE", path)
    size, digest = identity
    if (
        type(size) is not int
        or not 0 <= size <= core.RECORD_LIMIT
        or type(digest) is not str
        or not core._SHA.fullmatch(digest)
    ):
        core.fail("CLAIM60_IDENTITY_TYPE", path)
    if type(raw) is not bytes or len(raw) != size or core.sha(raw) != digest:
        core.fail(code, path)


def verify_public_inputs(public_bytes, review_bytes):
    """Validate caller-owned immutable PUBLIC snapshots, without any I/O."""
    core._fields(public_bytes, PUBLIC_IDENTITIES, "$.public")
    for path, identity in PUBLIC_IDENTITIES.items():
        _check_bytes(
            public_bytes[path],
            identity,
            "CLAIM60_PUBLIC_RAW_IDENTITY",
            "$.public." + path,
        )
    core._fields(review_bytes, REVIEWS, "$.reviews")
    for name, review in REVIEWS.items():
        _check_bytes(
            review_bytes[name],
            review[2:],
            "CLAIM60_REVIEW_RAW_IDENTITY",
            "$.reviews." + name,
        )
    # A successful return is consistency only, never a permit/receipt/token.


def _verify_owned_mapping(
    data_bytes, record_bytes, schema_bytes, *, source_identity, record_identity
):
    """Private pure helper; synthetic expectations do not change production None."""
    _check_bytes(
        record_bytes, record_identity, "CLAIM60_RECORD_RAW_IDENTITY", "$.record"
    )
    value = core.validate_record_shape(record_bytes, schema_bytes)
    _check_bytes(data_bytes, source_identity, "CLAIM60_SOURCE_RAW_IDENTITY", "$.source")
    derived = core._derive_mapping(
        data_bytes, size=source_identity[0], digest=source_identity[1]
    )
    core._verify_mapping_record(value, derived)
    return value
