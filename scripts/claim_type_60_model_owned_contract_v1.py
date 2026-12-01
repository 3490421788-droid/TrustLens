"""P4 invented model bytes only. No real decode policy or model constructor."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from types import MappingProxyType

MODEL_NAMES = (
    "README.md",
    "added_tokens.json",
    "config.json",
    "evidence/MacBERT-LICENSE",
    "evidence/MacBERT-README_EN.md",
    "pytorch_model.bin",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "vocab.txt",
)
PUBLIC_IDENTITIES = {
    "scripts/claim_type_60_training_contract_v1.py": (
        23329,
        "cf72e69a68406ba5861df239f28d3ce3d76e88ba7c0109b725e592159f0399aa",
    ),
    "scripts/claim_type_60_training_gate_v1.py": (
        2525,
        "1c4960e5aa9604ea3493b279918547ea76c44f8a2ac770e2f2dbdccedec3fb04",
    ),
    "scripts/claim_type_60_macbert_backend_v1.py": (
        8283,
        "04179ea7cdaebff40bec0cef714be5f009ae64c9ebb6243d1d3023975dcf6a50",
    ),
    "scripts/run_claim_type_60_training_v1.py": (
        17107,
        "77534f952f445e6c517026b0214898cd924f0042504b7f3a78f601f253ff3b64",
    ),
    "scripts/claim_type_macbert_backend.py": (
        21153,
        "9bd26cb29a97dd911b1e929b9cd4dc5b96ca913d7e4f1f38e6f7f196b04eeb9f",
    ),
    "scripts/validate_claim_training_model_snapshot.py": (
        6976,
        "8996b18d8f082c026e4c635c72d0cb8ec9e7aa3b2e7074019d3b1cee012b1182",
    ),
    "scripts/claim_type_60_label_use_core_v1.py": (
        25594,
        "b140a770ef2d029c6db6f3a5750d95e6e1c992074573b9de93c521c6bee23b71",
    ),
    "scripts/claim_type_60_consumer_contract_v1.py": (
        4052,
        "577239c2e569358afd3f3802a791945aa0c66920a657b6d3849764d2588b9bf3",
    ),
    "scripts/claim_type_60_execution_gate_v1.py": (
        2772,
        "8c20dba443400abb17590d26efacfe18d491a7158fd639fc65a001d082d28113",
    ),
    "scripts/claim_type_60_consumer_v1.py": (
        4124,
        "69903504879b479f14df1b82826904fe28eb526f40166fb4b696a9fa24a43a09",
    ),
    "configs/experiments/claim_type_60_training_v1.candidate.json": (
        2000,
        "bc6133fac2eeaf8ce84a60b85a291ba9fe95d71e08880c8e8a3d10be4a7e5213",
    ),
}
REVIEWS = {
    "content": (
        "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5",
        "docs/reviews/a-claim-type-development-v3-2026-09-15/README.md",
        5403,
        "40958cc7cf607926ed279e93c4367d6573f2aabf197eccb5e30895ef2cf8e989",
    ),
    "label_use": (
        "273a64979c29aa0a9f456409fd3e006469f8a74a",
        "docs/reviews/a-claim-type-60-label-use-decision-2026-10-01.md",
        8559,
        "3690839348592f0a2f24b1024f9db50321a4a0b1180e12c0b36945008e13962b",
    ),
    "scope": (
        "2d26f5f85dac0dcc4908e15fd407795360f6b28c",
        "docs/reviews/a-claim-type-60-external-record-scope-review-2026-10-01.md",
        12654,
        "669f57aae19839cdc1ada8c38066f48160bb87a3b8eca805792bcfdcdb2c74f0",
    ),
    "r1_pass": (
        "4f711e793f4b3e301a8c3326f7467296d566b33a",
        "docs/reviews/a-claim60-stage-r1-product-review-2026-10-01.md",
        11517,
        "f9738f833ad2c2b86aa581c9b89c97789ee58ce061c0ee3b8cb7cee0d57962d6",
    ),
    "ep_pass": (
        "71440eb3d26621f2171248ea464e407730b6fbe9",
        "docs/reviews/a-train60-e-p-product-review-2026-10-04.md",
        13247,
        "914a0c30048cc4337fcd30b81c97dbef38b01c369f6d744fb770675b9344b645",
    ),
    "p4_scope": (
        "efad43d11f894e3272ba86a27288f534098c068b",
        "docs/reviews/a-train60-next-scopes-review-2026-10-05.md",
        24154,
        "1ffca3ce544da49b969e07f7da9073adf9a2eb9c97cac17e4062f0ac08356293",
    ),
}
FIXTURE_VALUES = {n: ("P4_INVENTED_MEMBER:" + n + "\n").encode() for n in MODEL_NAMES}
FIXTURE_IDENTITIES = {
    n: (len(v), hashlib.sha256(v).hexdigest()) for n, v in FIXTURE_VALUES.items()
}
DOMAIN = "claim60.p4.synthetic.model.v1"
LIMIT = 1048576


class OwnedModelError(ValueError):
    pass


def fail(code):
    raise OwnedModelError(code)


def identity(raw):
    if type(raw) is not bytes:
        fail("P4_BYTES_TYPE")
    return len(raw), hashlib.sha256(raw).hexdigest()


def mapping(values, expected, code):
    if type(values) not in (dict, MappingProxyType) or any(
        type(k) is not str for k in values
    ):
        fail("P4_MAPPING_TYPE")
    if set(values) != set(expected):
        fail("P4_MAPPING_FIELDS")
    copy = dict(values)
    for key, value in copy.items():
        if type(value) is not bytes or identity(value) != expected[key]:
            fail(code)
    return MappingProxyType(copy)


def public_snapshots(public_bytes, review_bytes):
    public = mapping(public_bytes, PUBLIC_IDENTITIES, "P4_PUBLIC_RAW")
    reviews = mapping(
        review_bytes, {k: v[2:] for k, v in REVIEWS.items()}, "P4_REVIEW_RAW"
    )
    return public, reviews


def identities(values):
    if (
        type(values) not in (dict, MappingProxyType)
        or any(type(k) is not str for k in values)
        or set(values) != set(MODEL_NAMES)
    ):
        fail("P4_IDENTITIES_TYPE")
    copy = dict(values)
    for name, value in copy.items():
        if (
            type(value) is not tuple
            or len(value) != 2
            or type(value[0]) is not int
            or not 0 < value[0] <= LIMIT
            or type(value[1]) is not str
            or len(value[1]) != 64
            or any(c not in "0123456789abcdef" for c in value[1])
        ):
            fail("P4_IDENTITY_TYPE")
        if value != FIXTURE_IDENTITIES[name]:
            fail("P4_REAL_MODEL_FORBIDDEN")
    return MappingProxyType(copy)


@dataclass(frozen=True, slots=True)
class OwnedSyntheticModelBytes:
    members: MappingProxyType = field(repr=False)
    member_identities: MappingProxyType
    public_bytes: MappingProxyType = field(repr=False)
    review_bytes: MappingProxyType = field(repr=False)
    domain: str = field(default=DOMAIN, init=False)
    production_execution_authorized: bool = field(default=False, init=False)
    real_model_loaded: bool = field(default=False, init=False)

    def __post_init__(self):
        public, reviews = public_snapshots(self.public_bytes, self.review_bytes)
        ids = identities(self.member_identities)
        members = mapping(self.members, dict(ids), "P4_MEMBER_RAW")
        if sum(len(v) for v in members.values()) > LIMIT:
            fail("P4_MEMBER_LIMIT")
        for k, v in (
            ("members", members),
            ("member_identities", ids),
            ("public_bytes", public),
            ("review_bytes", reviews),
        ):
            object.__setattr__(self, k, v)
        validate_owned(self)


def validate_owned(owned):
    if (
        type(owned) is not OwnedSyntheticModelBytes
        or type(owned.domain) is not str
        or owned.domain != DOMAIN
    ):
        fail("P4_MODEL_DOMAIN")
    if (
        owned.production_execution_authorized is not False
        or owned.real_model_loaded is not False
    ):
        fail("P4_AUTHORITY")
    if any(
        type(getattr(owned, k)) is not MappingProxyType
        for k in ("members", "member_identities", "public_bytes", "review_bytes")
    ):
        fail("P4_IMMUTABLE")
    public_snapshots(owned.public_bytes, owned.review_bytes)
    ids = identities(owned.member_identities)
    mapping(owned.members, dict(ids), "P4_MEMBER_RAW")
    if sum(len(v) for v in owned.members.values()) > LIMIT:
        fail("P4_MEMBER_LIMIT")


@dataclass(frozen=True, slots=True)
class FakeLoadedModel:
    member_names: tuple[str, ...]
    member_identities: tuple[tuple[str, tuple[int, str]], ...]
    domain: str = field(default="claim60.p4.fake.loaded.v1", init=False)
    real_model_loaded: bool = field(default=False, init=False)
    production_execution_authorized: bool = field(default=False, init=False)

    def __post_init__(self):
        validate_fake_loaded(self)


def validate_fake_loaded(value):
    if (
        type(value) is not FakeLoadedModel
        or type(value.domain) is not str
        or value.domain != "claim60.p4.fake.loaded.v1"
    ):
        fail("P4_LOADED_DOMAIN")
    if (
        value.real_model_loaded is not False
        or value.production_execution_authorized is not False
    ):
        fail("P4_AUTHORITY")
    if (
        type(value.member_names) is not tuple
        or any(type(n) is not str for n in value.member_names)
        or value.member_names != MODEL_NAMES
    ):
        fail("P4_LOADED_MEMBERS")
    if type(value.member_identities) is not tuple or len(value.member_identities) != 10:
        fail("P4_LOADED_IDENTITIES")
    ids = {}
    for entry in value.member_identities:
        if (
            type(entry) is not tuple
            or len(entry) != 2
            or type(entry[0]) is not str
            or entry[0] in ids
        ):
            fail("P4_LOADED_IDENTITIES")
        ids[entry[0]] = entry[1]
    identities(ids)


class FakeDecoder:
    """No real format interpretation: verifies a fixed invented marker only."""

    __slots__ = ("events", "fail_member")

    def __init__(self, *, fail_member=None):
        if fail_member is not None and (
            type(fail_member) is not str or fail_member not in MODEL_NAMES
        ):
            fail("P4_FAKE_FAILURE_TYPE")
        self.fail_member = fail_member
        self.events = []

    def decode(self, name, raw):
        self.events.append(name)
        if name == self.fail_member:
            fail("P4_FAKE_DECODE_FAILED")
        if (
            type(name) is not str
            or name not in MODEL_NAMES
            or type(raw) is not bytes
            or raw != FIXTURE_VALUES[name]
        ):
            fail("P4_FAKE_DECODE_INPUT")
