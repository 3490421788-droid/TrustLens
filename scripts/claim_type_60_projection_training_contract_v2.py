"""P5 closed synthetic protocol consistency; no trusted producer or real capability."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from types import MappingProxyType
from typing import Any

LABELS = ("efficacy", "absolute", "time_bound", "medical", "endorsement")
DATA_COUNT = 60
RECORD_LIMIT = 131072
LIMIT = 1048576
SCHEMA_SHA = "115aeb4647799ae39783a312e876913707e053e3c852ce2a080f3dc6e968346c"
ROW_DOMAIN = b"trustlens.claim60.row.v1\x00"
MAP_DOMAIN = b"trustlens.claim60.mapping.v1\x00"
_SHA = re.compile(r"[0-9a-f]{64}\Z")
PREFIX = "SYNTHETIC_C2_"
DOMAIN = "claim60.p5.synthetic.projection.v2"
PROJECTION_DOMAIN = "claim60.p3.synthetic.dual-view.v2"
ALGORITHM = "p2_to_c2_prefix_whole_span_v1"
DEPENDENCIES = {
    "p2_product": "ff6d96498ea2108570b69de61b0e51983364ae18",
    "p2_actual_a": "22c524087ddd509651501ae5e9a4a688618c8bc8",
    "c2_product": "2d759050c3d5bfb8ff18963c91f7089baaee3605",
    "c2_actual_a": "efad43d11f894e3272ba86a27288f534098c068b",
}
LINEAGE = {
    "p3_product": "572df4457b3a57a201e1c12a755d57f56762790d",
    "p3_actual_a": "264f1927e4451fed098baf3a012c9b9c8e614e61",
    "p4_product": "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
    "p4_actual_a": "563bb0ec05df4c0a6c548ab57923668f2042d2bf",
    "p5_scope_a": "a5809425aac975287c8da1d528cf3a8ca696deec",
}
FLAGS = (
    "read_permission_granted",
    "record_byte_reviewed",
    "authority_verified",
    "production_execution_authorized",
    "formal_metrics",
    "model_training_performed",
    "real_model_loaded",
)
SCHEMA_PATH = "configs/data/claim_type_60_label_use_record_v1.schema.json"
P3_REF = LINEAGE["p3_product"]
P4_REF = LINEAGE["p4_product"]
OFFICIAL_SOURCE = (
    94573,
    "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140",
)


class ProjectionError(ValueError):
    pass


def fail(code, path="$"):
    raise ProjectionError("P5_" + code + ":" + path)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    if type(raw) is not bytes:
        fail("BYTES_TYPE")
    return len(raw), sha(raw)


ROW_FIELDS = frozenset(
    {
        "approved_at",
        "approved_labels",
        "created_by_role",
        "dataset_role",
        "dataset_version",
        "development_partition",
        "factual_truth_label",
        "group_id",
        "license_or_permission",
        "proposed_labels",
        "review_status",
        "reviewed_by_role",
        "sample_id",
        "source",
        "split_frozen",
        "split_proposal",
        "target",
        "template_family_id",
        "text",
        "text_sha256",
        "training_authorized",
    }
)
SOURCE_FIELDS = frozenset(
    {
        "exact_model_id",
        "exact_model_id_status",
        "external_text_copied",
        "generation_tool",
        "human_responsibility",
        "recipe_version",
        "source_type",
    }
)
PERMISSION_FIELDS = frozenset(
    {
        "allowed_uses",
        "basis",
        "public_redistribution",
        "status",
        "synthetic_disclosure_required",
    }
)
STATIC_IDENTITIES = {
    (
        "P3",
        "22c524087ddd509651501ae5e9a4a688618c8bc8",
        "docs/reviews/a-claim60-p2-product-review-2026-10-05.md",
    ): (3299, "b0741f7aa778562c6e219b15c053f8963eac21cfdc651f5573131037e7aa98e6"),
    (
        "P3",
        "264f1927e4451fed098baf3a012c9b9c8e614e61",
        "docs/reviews/a-claim60-p3s-product-review-2026-10-06.md",
    ): (5757, "76b029b855c6ae184a535fe98bfd7ec53ab9ad345d5d057f5ae963748f9da959"),
    (
        "P3",
        "264f1927e4451fed098baf3a012c9b9c8e614e61",
        "docs/reviews/a-cpu-f0-claim60-p3s-products-20261006/decision.json",
    ): (2667, "6e0a35d2ff42e7c752be4eea0262029bdfed53a42b8046128f53012cf005dcdb"),
    (
        "P3",
        "273a64979c29aa0a9f456409fd3e006469f8a74a",
        "docs/reviews/a-claim-type-60-label-use-decision-2026-10-01.md",
    ): (8559, "3690839348592f0a2f24b1024f9db50321a4a0b1180e12c0b36945008e13962b"),
    (
        "P3",
        "2d26f5f85dac0dcc4908e15fd407795360f6b28c",
        "docs/reviews/a-claim-type-60-external-record-scope-review-2026-10-01.md",
    ): (12654, "669f57aae19839cdc1ada8c38066f48160bb87a3b8eca805792bcfdcdb2c74f0"),
    (
        "P3",
        "2fb3f04cad61596d4c342d7984177c42cfa1f614",
        "docs/reviews/a-claim60-p2-scope-r1-review-2026-10-05.md",
    ): (9619, "2df528ad1d7f49c3d3d42f7f0e6ffe32fca39ef33e2d1a6e8d8e1796f24bdb97"),
    (
        "P3",
        "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5",
        "docs/reviews/a-claim-type-development-v3-2026-09-15/README.md",
    ): (5403, "40958cc7cf607926ed279e93c4367d6573f2aabf197eccb5e30895ef2cf8e989"),
    (
        "P3",
        "4f711e793f4b3e301a8c3326f7467296d566b33a",
        "docs/reviews/a-claim60-stage-r1-product-review-2026-10-01.md",
    ): (11517, "f9738f833ad2c2b86aa581c9b89c97789ee58ce061c0ee3b8cb7cee0d57962d6"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "configs/data/claim_type_60_label_use_record_v1.candidate.json",
    ): (2309, "a2be3e2c46457dea65bc78ea9e06955da99b3961ec6e971844ca6cd6a0ae5622"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "configs/data/claim_type_60_label_use_record_v1.schema.json",
    ): (8909, "115aeb4647799ae39783a312e876913707e053e3c852ce2a080f3dc6e968346c"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/build_claim_type_60_label_use_record_v1.py",
    ): (1245, "9e2af1cac7ac25864aa772c71e23874c06f40b1d968dfababb420561b7bcc91b"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_consumer_contract_v1.py",
    ): (13202, "1cf288aa5a686f2a3b3692e1a10f2ffb463fc88d0e61fb42946a7da5752a49e0"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_consumer_v1.py",
    ): (4903, "ddc29787921b8a8ffeb43397612dcd24d8f205f95e9233907b4d9dba334a26ae"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_execution_gate_v1.py",
    ): (2841, "8c07f491967ee91495b9905f4f64867657cf3be94610d2419b15035a68b529ee"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_label_use_core_v1.py",
    ): (25594, "b140a770ef2d029c6db6f3a5750d95e6e1c992074573b9de93c521c6bee23b71"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_owned_input_contract_v1.py",
    ): (13424, "a9b2fd458cd14e15032a559be6cb911fa1d81b1cba20689b46a40386ed5964ba"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_owned_input_gate_v1.py",
    ): (1033, "a1f5b96885ed27e1014fdfc696be055077a652d606f3fa48131b2cbd65c1f8ba"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_pair_adapter_contract_v2.py",
    ): (19164, "3f4f645ecab33cb1d1b6c3f25d01473dfaf4df1099b401ed94ed4aa3fd745d27"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_pair_adapter_evidence_v2.py",
    ): (1093, "1b97fa4865e47e52628856718ef417bd3593ec353943e1e89eddae911fcdb7b6"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/claim_type_60_pair_adapter_gate_v2.py",
    ): (1330, "cbcf3ef71d7e8e5d99a4902e3da24db65a77afc3c6f3acf1857ccb63116c443f"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/consume_claim_type_60_pair_adapter_v2.py",
    ): (1991, "267af1af8f0d8ef92f66e5ba181911c2023ddd7c45e72249bef21eb9c2c81f94"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/launch_claim_type_60_owned_input_v1.py",
    ): (1500, "c411ce4c6ab974affa89e406e8a7521144c8a1b8ec81e70f83d0ada0ed39d383"),
    (
        "P3",
        "572df4457b3a57a201e1c12a755d57f56762790d",
        "scripts/validate_claim_type_60_label_use_candidate_v1.py",
    ): (5763, "d044b090685056d959b2cf02afc1be4c73bb79cc64a237013a91f696060f9c1e"),
    (
        "P3",
        "698d27d176f21c7fdf391f16c2e9cf0dd7c3112d",
        "docs/reviews/a-claim60-p3s-r1-scope-20261006/scope-permission.json",
    ): (4052, "9959c8a7b7406cfc19f42aed2765301c91ef4119468ea355b2d786f7ecb27e8b"),
    (
        "P3",
        "698d27d176f21c7fdf391f16c2e9cf0dd7c3112d",
        "docs/reviews/a-claim60-p3s-r1-scope-review-2026-10-06.md",
    ): (9733, "76139ba28094dba4c1f90b65944d6df2d4c4879440dfbd9d909332b845b04883"),
    (
        "P3",
        "efad43d11f894e3272ba86a27288f534098c068b",
        "docs/reviews/a-train60-next-scopes-20261005/claim60-c2-r1-product-decision.json",
    ): (1940, "1ac7a2639c525d57c2d460e81f7177aff3ae0c26e69f177dd27fb903bb5d38af"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "configs/experiments/claim_type_60_training_v1.candidate.json",
    ): (2000, "bc6133fac2eeaf8ce84a60b85a291ba9fe95d71e08880c8e8a3d10be4a7e5213"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_consumer_contract_v1.py",
    ): (4052, "577239c2e569358afd3f3802a791945aa0c66920a657b6d3849764d2588b9bf3"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_consumer_v1.py",
    ): (4124, "69903504879b479f14df1b82826904fe28eb526f40166fb4b696a9fa24a43a09"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_execution_gate_v1.py",
    ): (2772, "8c20dba443400abb17590d26efacfe18d491a7158fd639fc65a001d082d28113"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_label_use_core_v1.py",
    ): (25594, "b140a770ef2d029c6db6f3a5750d95e6e1c992074573b9de93c521c6bee23b71"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_macbert_backend_v1.py",
    ): (8283, "04179ea7cdaebff40bec0cef714be5f009ae64c9ebb6243d1d3023975dcf6a50"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_model_owned_contract_v1.py",
    ): (9636, "b3ee11b8e3e6a1593850e7db9eed7c242cb0cd6a10211f94cbe1c927e093c973"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_model_owned_gate_v1.py",
    ): (1058, "2b898b1e7223409e82cd901877c5801106a017481e53a3422e8a58ea5d1b41f4"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_training_contract_v1.py",
    ): (23329, "cf72e69a68406ba5861df239f28d3ce3d76e88ba7c0109b725e592159f0399aa"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_60_training_gate_v1.py",
    ): (2525, "1c4960e5aa9604ea3493b279918547ea76c44f8a2ac770e2f2dbdccedec3fb04"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/claim_type_macbert_backend.py",
    ): (21153, "9bd26cb29a97dd911b1e929b9cd4dc5b96ca913d7e4f1f38e6f7f196b04eeb9f"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/load_claim_type_60_model_owned_cpu_v1.py",
    ): (1811, "a712d09e34fb61f5edc74e6ba129ad5eb213104239f0d6fbb142b2fff825ec68"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/read_claim_type_60_model_owned_v1.py",
    ): (985, "0882f23bbc8403eaebfd1a3fcc2ac53694d00b80d25fdfd560fe7db6cdeaa2fa"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/run_claim_type_60_training_v1.py",
    ): (17107, "77534f952f445e6c517026b0214898cd924f0042504b7f3a78f601f253ff3b64"),
    (
        "P4",
        "1644ae6d10f8029f1cafc093e50205f0ab62a3d8",
        "scripts/validate_claim_training_model_snapshot.py",
    ): (6976, "8996b18d8f082c026e4c635c72d0cb8ec9e7aa3b2e7074019d3b1cee012b1182"),
    (
        "P4",
        "273a64979c29aa0a9f456409fd3e006469f8a74a",
        "docs/reviews/a-claim-type-60-label-use-decision-2026-10-01.md",
    ): (8559, "3690839348592f0a2f24b1024f9db50321a4a0b1180e12c0b36945008e13962b"),
    (
        "P4",
        "2d26f5f85dac0dcc4908e15fd407795360f6b28c",
        "docs/reviews/a-claim-type-60-external-record-scope-review-2026-10-01.md",
    ): (12654, "669f57aae19839cdc1ada8c38066f48160bb87a3b8eca805792bcfdcdb2c74f0"),
    (
        "P4",
        "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5",
        "docs/reviews/a-claim-type-development-v3-2026-09-15/README.md",
    ): (5403, "40958cc7cf607926ed279e93c4367d6573f2aabf197eccb5e30895ef2cf8e989"),
    (
        "P4",
        "4f711e793f4b3e301a8c3326f7467296d566b33a",
        "docs/reviews/a-claim60-stage-r1-product-review-2026-10-01.md",
    ): (11517, "f9738f833ad2c2b86aa581c9b89c97789ee58ce061c0ee3b8cb7cee0d57962d6"),
    (
        "P4",
        "563bb0ec05df4c0a6c548ab57923668f2042d2bf",
        "docs/reviews/a-claim60-p4-r1-product-20261005/decision.json",
    ): (2990, "d8e60a6968c4ef3d3128caea12ad63d183df55979688b671912a8498517309af"),
    (
        "P4",
        "563bb0ec05df4c0a6c548ab57923668f2042d2bf",
        "docs/reviews/a-claim60-p4-r1-product-review-2026-10-05.md",
    ): (9862, "18f534c20de0cfa6070a36d460bc6b5952dc9cfb433e93cd2afd53acf84b7c6f"),
    (
        "P4",
        "71440eb3d26621f2171248ea464e407730b6fbe9",
        "docs/reviews/a-train60-e-p-product-review-2026-10-04.md",
    ): (13247, "914a0c30048cc4337fcd30b81c97dbef38b01c369f6d744fb770675b9344b645"),
    (
        "P4",
        "efad43d11f894e3272ba86a27288f534098c068b",
        "docs/reviews/a-train60-next-scopes-review-2026-10-05.md",
    ): (24154, "1ffca3ce544da49b969e07f7da9073adf9a2eb9c97cac17e4062f0ac08356293"),
    (
        "P5",
        "a5809425aac975287c8da1d528cf3a8ca696deec",
        "docs/reviews/a-claim60-p5s-scope-review-2026-10-06.md",
    ): (6073, "81b83670b4c203e58cadcca00c4576d1ef2301cc82074e6336638a546caedc64"),
    (
        "P5",
        "a5809425aac975287c8da1d528cf3a8ca696deec",
        "docs/reviews/a-p5s-final-f-scopes-20261006/p5s-scope-permission.json",
    ): (4528, "f31420ac5f286ec7a50b52aebfaeb208bdf08f758b94d5b70c33e2459fbf17d1"),
}
P4_REVIEW_KEYS = {
    "content": (
        "P4",
        "4017c3ce34bdc0f65e45f1b856fa97b3b34796b5",
        "docs/reviews/a-claim-type-development-v3-2026-09-15/README.md",
    ),
    "ep_pass": (
        "P4",
        "71440eb3d26621f2171248ea464e407730b6fbe9",
        "docs/reviews/a-train60-e-p-product-review-2026-10-04.md",
    ),
    "label_use": (
        "P4",
        "273a64979c29aa0a9f456409fd3e006469f8a74a",
        "docs/reviews/a-claim-type-60-label-use-decision-2026-10-01.md",
    ),
    "p4_scope": (
        "P4",
        "efad43d11f894e3272ba86a27288f534098c068b",
        "docs/reviews/a-train60-next-scopes-review-2026-10-05.md",
    ),
    "r1_pass": (
        "P4",
        "4f711e793f4b3e301a8c3326f7467296d566b33a",
        "docs/reviews/a-claim60-stage-r1-product-review-2026-10-01.md",
    ),
    "scope": (
        "P4",
        "2d26f5f85dac0dcc4908e15fd407795360f6b28c",
        "docs/reviews/a-claim-type-60-external-record-scope-review-2026-10-01.md",
    ),
}


def _finite_unicode(value: Any, path: str = "$") -> None:
    if type(value) is float and not math.isfinite(value):
        fail("NONFINITE", path)
    if type(value) is str:
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            fail("UNICODE_INVALID", path)
    elif type(value) is dict:
        for k, v in value.items():
            _finite_unicode(k, path + ".<key>")
            _finite_unicode(v, path + "." + k if len(k) <= 64 else path + ".<long-key>")
    elif type(value) is list:
        for i, v in enumerate(value):
            _finite_unicode(v, f"{path}[{i}]")


def canonical(value: Any) -> bytes:
    _finite_unicode(value)
    try:
        return (
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        fail("CANONICAL_INVALID")


def strict_json(payload: bytes, *, limit: int = RECORD_LIMIT) -> Any:
    if type(payload) is not bytes:
        fail("BYTES_REQUIRED")
    if len(payload) > limit:
        fail("SIZE_LIMIT")
    if (
        payload.startswith(b"\xef\xbb\xbf")
        or b"\r" in payload
        or not payload.endswith(b"\n")
    ):
        fail("UTF8_LF_REQUIRED")

    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                fail("DUPLICATE_KEY")
            result[key] = value
        return result

    def constant(_):
        fail("NONFINITE")

    try:
        value = json.loads(
            payload.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant
        )
        _finite_unicode(value)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        fail("JSON_INVALID")
    return value


def exact(actual: Any, expected: Any, path: str = "$") -> None:
    if type(actual) is not type(expected):
        fail("TYPE", path)
    if type(expected) is dict:
        if set(actual) != set(expected):
            fail("FIELDS", path)
        for key in expected:
            exact(actual[key], expected[key], path + "." + key)
    elif type(expected) is list:
        if len(actual) != len(expected):
            fail("LENGTH", path)
        for i, (a, e) in enumerate(zip(actual, expected, strict=True)):
            exact(a, e, f"{path}[{i}]")
    elif actual != expected:
        fail("VALUE", path)


def _fields(value, keys, path):
    if type(value) is not dict or set(value) != set(keys):
        fail("FIELDS", path)


def _string(value, path, *, nullable=False):
    if nullable and value is None:
        return
    if type(value) is not str or not value or len(value) > 4096:
        fail("STRING", path)


def _derive_mapping(payload: bytes, *, size: int, digest: str) -> dict[str, Any]:
    """Pure helper; rebound expectations in tests are synthetic, not authority."""
    if type(size) is not int or type(digest) is not str or not _SHA.fullmatch(digest):
        fail("IDENTITY_TYPE")
    if type(payload) is not bytes or len(payload) != size or sha(payload) != digest:
        fail("DATA_RAW_IDENTITY")
    if (
        size > RECORD_LIMIT
        or payload.startswith(b"\xef\xbb\xbf")
        or b"\r" in payload
        or not payload.endswith(b"\n")
    ):
        fail("UTF8_LF_REQUIRED")
    # Split only LF; Unicode separator characters within text aren't row breaks.
    lines = [line + b"\n" for line in payload[:-1].split(b"\n")]
    if len(lines) != DATA_COUNT:
        fail("ROW_COUNT")
    mapping, ids, hashes = [], set(), set()
    for index, raw in enumerate(lines, 1):
        row = strict_json(raw)
        path = f"$[{index}]"
        _fields(row, ROW_FIELDS, path)
        for field in (
            "sample_id",
            "group_id",
            "text",
            "text_sha256",
            "created_by_role",
            "template_family_id",
        ):
            _string(row[field], path + "." + field)
        for field in ("reviewed_by_role", "approved_at"):
            _string(row[field], path + "." + field, nullable=True)
        if len(row["sample_id"]) > 128 or row["sample_id"] in ids:
            fail("ROW_ID", path)
        if (
            not _SHA.fullmatch(row["text_sha256"])
            or sha(row["text"].encode("utf-8")) != row["text_sha256"]
        ):
            fail("TEXT_SHA", path)
        if row["text_sha256"] in hashes:
            fail("DUPLICATE_TEXT_SHA", path)
        ids.add(row["sample_id"])
        hashes.add(row["text_sha256"])
        fixed = {
            "approved_labels": None,
            "reviewed_by_role": None,
            "approved_at": None,
            "review_status": "draft",
            "training_authorized": False,
            "factual_truth_label": None,
            "dataset_version": "claim_type_development_pipeline_smoke_2026-09-15_v3",
            "dataset_role": "development_pipeline_smoke",
            "development_partition": "development",
            "split_proposal": None,
            "split_frozen": False,
        }
        for key, expected in fixed.items():
            exact(row[key], expected, path + "." + key)
        target = row["target"]
        exact(target, {"start": 0, "end": len(row["text"])}, path + ".target")
        source = row["source"]
        _fields(source, SOURCE_FIELDS, path + ".source")
        for key in SOURCE_FIELDS - {"external_text_copied", "exact_model_id"}:
            _string(source[key], path + ".source." + key)
        _string(
            source["exact_model_id"], path + ".source.exact_model_id", nullable=True
        )
        exact(
            source["source_type"],
            "team_created_ai_assisted_synthetic_text",
            path + ".source.source_type",
        )
        exact(
            source["external_text_copied"], False, path + ".source.external_text_copied"
        )
        permission = row["license_or_permission"]
        _fields(permission, PERMISSION_FIELDS, path + ".license_or_permission")
        for key in ("status", "basis"):
            _string(permission[key], path + ".license_or_permission." + key)
        for key, expected in (
            ("public_redistribution", False),
            ("synthetic_disclosure_required", True),
        ):
            exact(permission[key], expected, path + ".license_or_permission." + key)
        uses = permission["allowed_uses"]
        if (
            type(uses) is not list
            or any(type(x) is not str or not x for x in uses)
            or len(set(uses)) != len(uses)
            or "internal_supervised_training_pipeline_smoke_after_independent_approval"
            not in uses
        ):
            fail("PERMISSION_USES", path)
        labels = row["proposed_labels"]
        if (
            type(labels) is not list
            or any(type(x) is not str or x not in LABELS for x in labels)
            or len(set(labels)) != len(labels)
        ):
            fail("LABELS", path)
        entry = {
            "ordinal": index,
            "sample_id": row["sample_id"],
            "text_sha256": row["text_sha256"],
            "source_row_raw_sha256": sha(raw),
            "target": dict(target),
            "proposed_labels": list(labels),
            "label_vector": [int(x in labels) for x in LABELS],
        }
        entry["row_identity_sha256"] = sha(ROW_DOMAIN + canonical(entry))
        mapping.append(entry)
    return {"mapping": mapping, "mapping_sha256": sha(MAP_DOMAIN + canonical(mapping))}


def _schema_validate(value, schema, path="$"):
    types = {
        "object": dict,
        "array": list,
        "string": str,
        "integer": int,
        "boolean": bool,
        "null": type(None),
    }
    if "type" in schema and type(value) is not types[schema["type"]]:
        fail("TYPE", path)
    if "const" in schema:
        exact(value, schema["const"], path)
    if "enum" in schema and not any(
        type(value) is type(x) and value == x for x in schema["enum"]
    ):
        fail("ENUM", path)
    if type(value) is dict:
        _fields(value, schema["required"], path)
        for key in schema["properties"]:
            _schema_validate(value[key], schema["properties"][key], path + "." + key)
    if type(value) is list:
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get(
            "maxItems", RECORD_LIMIT
        ):
            fail("LENGTH", path)
        if schema.get("uniqueItems") and len({canonical(x) for x in value}) != len(
            value
        ):
            fail("UNIQUE", path)
        for i, item in enumerate(value):
            _schema_validate(item, schema["items"], f"{path}[{i}]")
    if type(value) is str:
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get(
            "maxLength", RECORD_LIMIT
        ):
            fail("STRING_LENGTH", path)
        if "pattern" in schema and not re.fullmatch(schema["pattern"], value):
            fail("PATTERN", path)
    if type(value) is int and (
        value < schema.get("minimum", -RECORD_LIMIT)
        or value > schema.get("maximum", RECORD_LIMIT)
    ):
        fail("RANGE", path)


def validate_record_shape(payload: bytes, schema_bytes: bytes) -> dict:
    if type(schema_bytes) is not bytes or sha(schema_bytes) != SCHEMA_SHA:
        fail("SCHEMA_RAW_IDENTITY")
    schema = strict_json(schema_bytes)
    value = strict_json(payload)
    _schema_validate(value, schema)
    if canonical(value) != payload:
        fail("RECORD_NONCANONICAL")
    return value


def _verify_mapping_record(value, derived):
    exact(value["mapping"], derived["mapping"], "$.mapping")
    exact(value["mapping_sha256"], derived["mapping_sha256"], "$.mapping_sha256")


def snapshots(value):
    if type(value) not in (dict, MappingProxyType):
        fail("SNAPSHOT_TYPE")
    for key in value:
        if (
            type(key) is not tuple
            or len(key) != 3
            or any(type(v) is not str for v in key)
        ):
            fail("SNAPSHOT_KEY_TYPE")
    if set(value) != set(STATIC_IDENTITIES):
        fail("SNAPSHOT_FIELDS")
    copy = dict(value)
    for key, raw in copy.items():
        if identity(raw) != STATIC_IDENTITIES[key]:
            fail("STATIC_RAW")
    return MappingProxyType(copy)


def checked_json(raw, limit=LIMIT):
    value = strict_json(raw, limit=limit)
    if canonical(value) != raw:
        fail("NONCANONICAL")
    return value


def scaffold(schema):
    def fill(node):
        if "const" in node:
            return strict_json(canonical(node["const"]))
        if node["type"] == "object":
            return {key: fill(v) for key, v in node["properties"].items()}
        fail("SCAFFOLD")

    return {
        key: fill(v)
        for key, v in schema["properties"].items()
        if key not in ("mapping", "mapping_sha256")
    }


def make_view(source, record, schema, mapping):
    def ref(raw):
        return {"size_bytes": len(raw), "sha256": sha(raw)}

    mapping_raw = canonical(mapping)
    return {
        "source_raw_utf8": source.decode("utf-8"),
        "record_raw_utf8": record.decode("utf-8"),
        "schema_raw_utf8": schema.decode("utf-8"),
        "source_identity": ref(source),
        "record_identity": ref(record),
        "schema_identity": ref(schema),
        "mapping_raw_utf8": mapping_raw.decode("utf-8"),
        "mapping_raw_sha256": sha(mapping_raw),
        "mapping_domain_digest": sha(MAP_DOMAIN + mapping_raw),
    }


def rederive(raw, static):
    frozen = snapshots(static)
    value = checked_json(raw)
    _fields(
        value,
        (
            "domain",
            "algorithm",
            "label_order",
            "original",
            "derived",
            "crosswalk",
            "dependencies",
            "flags",
        ),
        "$.projection",
    )
    original = value["original"]
    _fields(
        original,
        (
            "source_raw_utf8",
            "record_raw_utf8",
            "schema_raw_utf8",
            "source_identity",
            "record_identity",
            "schema_identity",
            "mapping_raw_utf8",
            "mapping_raw_sha256",
            "mapping_domain_digest",
        ),
        "$.original",
    )
    raws = []
    for key in ("source_raw_utf8", "record_raw_utf8", "schema_raw_utf8"):
        if type(original[key]) is not str:
            fail("VIEW_TYPE")
        raws.append(original[key].encode("utf-8"))
    source, record, schema_raw = raws
    if identity(source) == OFFICIAL_SOURCE:
        fail("REAL_SOURCE_FORBIDDEN")
    if schema_raw != frozen[("P3", P3_REF, SCHEMA_PATH)]:
        fail("SCHEMA_RAW")
    schema = strict_json(schema_raw, limit=RECORD_LIMIT)
    original_mapping = _derive_mapping(source, size=len(source), digest=sha(source))
    rows = [
        checked_json(line + b"\n", RECORD_LIMIT) for line in source[:-1].split(b"\n")
    ]
    if any(
        not r["sample_id"].startswith("synthetic_p2_")
        or not r["text"].startswith("P2_INVENTED_")
        for r in rows
    ):
        fail("ORIGINAL_MARKER")
    record_value = validate_record_shape(record, schema_raw)
    _verify_mapping_record(record_value, original_mapping)
    derived_rows = []
    for ordinal, row in enumerate(rows, 1):
        clone = strict_json(canonical(row))
        clone["sample_id"] = f"synthetic_c2_{ordinal:03d}"
        clone["text"] = PREFIX + row["text"]
        clone["text_sha256"] = sha(clone["text"].encode("utf-8"))
        clone["target"] = {"start": 0, "end": len(clone["text"])}
        derived_rows.append(clone)
    derived_source = b"".join(canonical(r) for r in derived_rows)
    if len(derived_source) > RECORD_LIMIT:
        fail("DERIVED_SOURCE_LIMIT")
    derived_mapping = _derive_mapping(
        derived_source, size=len(derived_source), digest=sha(derived_source)
    )
    derived_record = canonical(dict(scaffold(schema), **derived_mapping))
    if len(derived_record) > RECORD_LIMIT:
        fail("DERIVED_RECORD_LIMIT")
    validate_record_shape(derived_record, schema_raw)
    examples, crosswalk = [], []
    for row, dr, old, new in zip(
        rows,
        derived_rows,
        original_mapping["mapping"],
        derived_mapping["mapping"],
        strict=True,
    ):
        examples.append(
            {
                k: new[k]
                for k in (
                    "ordinal",
                    "sample_id",
                    "text_sha256",
                    "target",
                    "proposed_labels",
                    "label_vector",
                    "row_identity_sha256",
                )
            }
            | {"text": dr["text"]}
        )
        crosswalk.append(
            {
                "ordinal": old["ordinal"],
                "original_sample_id": old["sample_id"],
                "derived_sample_id": new["sample_id"],
                "original_text_sha256": old["text_sha256"],
                "derived_text_sha256": new["text_sha256"],
                "original_source_row_raw_sha256": old["source_row_raw_sha256"],
                "derived_source_row_raw_sha256": new["source_row_raw_sha256"],
                "original_row_identity_sha256": old["row_identity_sha256"],
                "derived_row_identity_sha256": new["row_identity_sha256"],
                "original_target": old["target"],
                "derived_target": new["target"],
                "embedded_original_target": {
                    "start": len(PREFIX),
                    "end": len(PREFIX) + len(row["text"]),
                },
                "proposed_labels": old["proposed_labels"],
                "label_vector": old["label_vector"],
            }
        )
    derived = make_view(
        derived_source, derived_record, schema_raw, derived_mapping["mapping"]
    )
    derived["examples"] = examples
    expected = {
        "domain": PROJECTION_DOMAIN,
        "algorithm": ALGORITHM,
        "label_order": list(LABELS),
        "original": make_view(source, record, schema_raw, original_mapping["mapping"]),
        "derived": derived,
        "crosswalk": crosswalk,
        "dependencies": dict(DEPENDENCIES),
        "flags": dict.fromkeys(FLAGS[:-1], False),
    }
    if canonical(expected) != raw:
        fail("DUAL_VIEW_BINDING")
    return frozen, expected


@dataclass(frozen=True, slots=True)
class FrozenSyntheticProjectionBatch:
    projection: bytes = dataclass_field(repr=False)
    static_bytes: MappingProxyType = dataclass_field(repr=False)
    examples: tuple[bytes, ...] = dataclass_field(repr=False)
    domain: str = dataclass_field(default=DOMAIN, init=False)
    read_permission_granted: bool = dataclass_field(default=False, init=False)
    record_byte_reviewed: bool = dataclass_field(default=False, init=False)
    authority_verified: bool = dataclass_field(default=False, init=False)
    production_execution_authorized: bool = dataclass_field(default=False, init=False)
    formal_metrics: bool = dataclass_field(default=False, init=False)
    model_training_performed: bool = dataclass_field(default=False, init=False)
    real_model_loaded: bool = dataclass_field(default=False, init=False)

    def __post_init__(self):
        object.__setattr__(self, "static_bytes", snapshots(self.static_bytes))
        validate_batch(self)


def validate_batch(batch):
    if type(batch) is not FrozenSyntheticProjectionBatch:
        fail("BATCH_TYPE")
    if type(batch.domain) is not str or batch.domain != DOMAIN:
        fail("BATCH_DOMAIN")
    if any(getattr(batch, k) is not False for k in FLAGS):
        fail("AUTHORITY")
    if (
        type(batch.static_bytes) is not MappingProxyType
        or type(batch.examples) is not tuple
        or any(type(x) is not bytes for x in batch.examples)
    ):
        fail("IMMUTABLE")
    _, value = rederive(batch.projection, batch.static_bytes)
    if batch.examples != tuple(canonical(e) for e in value["derived"]["examples"]):
        fail("BATCH_BINDING")
    return value


def make_synthetic_batch(projection, static_bytes):
    frozen, value = rederive(projection, static_bytes)
    return FrozenSyntheticProjectionBatch(
        projection, frozen, tuple(canonical(e) for e in value["derived"]["examples"])
    )


@dataclass(frozen=True, slots=True)
class FrozenSyntheticProjectionResult:
    batch: FrozenSyntheticProjectionBatch = dataclass_field(repr=False)
    result: bytes = dataclass_field(repr=False)
    domain: str = dataclass_field(default="claim60.p5.synthetic.result.v2", init=False)
    read_permission_granted: bool = dataclass_field(default=False, init=False)
    record_byte_reviewed: bool = dataclass_field(default=False, init=False)
    authority_verified: bool = dataclass_field(default=False, init=False)
    production_execution_authorized: bool = dataclass_field(default=False, init=False)
    formal_metrics: bool = dataclass_field(default=False, init=False)
    model_training_performed: bool = dataclass_field(default=False, init=False)
    real_model_loaded: bool = dataclass_field(default=False, init=False)

    def __post_init__(self):
        validate_result(self)


def validate_result(result):
    if type(result) is not FrozenSyntheticProjectionResult:
        fail("RESULT_TYPE")
    if (
        type(result.domain) is not str
        or result.domain != "claim60.p5.synthetic.result.v2"
        or any(getattr(result, k) is not False for k in FLAGS)
    ):
        fail("RESULT_AUTHORITY")
    value = validate_batch(result.batch)
    obj = checked_json(result.result)
    _fields(
        obj,
        (
            "domain",
            "lineage",
            "input",
            "model",
            "samples",
            "batch_sizes",
            "fake_steps",
            "fake_backwards",
            "ordinals",
            "fake_events",
            "diagnostic_synthetic_value",
            "flags",
            "anchors",
        ),
        "$.result",
    )
    sizes = [8] * 7 + [4]
    model_names = (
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
    expected_model = {
        name: {
            "size_bytes": len(("P4_INVENTED_MEMBER:" + name + "\n").encode()),
            "sha256": sha(("P4_INVENTED_MEMBER:" + name + "\n").encode()),
        }
        for name in model_names
    }
    fields = {
        "domain": "claim60.p5.synthetic.result.v2",
        "lineage": dict(LINEAGE),
        "input": {
            "projection_sha256": sha(result.batch.projection),
            "source": value["derived"]["source_identity"],
            "record": value["derived"]["record_identity"],
            "mapping_raw_sha256": value["derived"]["mapping_raw_sha256"],
            "mapping_domain_digest": value["derived"]["mapping_domain_digest"],
        },
        "model": expected_model,
        "samples": 60,
        "batch_sizes": sizes,
        "fake_steps": 8,
        "fake_backwards": 8,
        "ordinals": list(range(1, 61)),
        "fake_events": [
            s
            for _ in sizes
            for s in (
                "synthetic_fake_forward",
                "synthetic_fake_backward",
                "synthetic_fake_step",
            )
        ],
        "flags": dict.fromkeys(FLAGS, False),
        "anchors": {
            "PROJECTION_TRAINING_PERMIT": None,
            "TRUSTED_PROJECTION_AUTHORITY": None,
            "PROJECTION_BYTE_REVIEW": None,
        },
    }
    for key, val in fields.items():
        exact(obj[key], val, "$." + key)
    loss = obj["diagnostic_synthetic_value"]
    if type(loss) is not float or not math.isfinite(loss):
        fail("RESULT_NONFINITE")
    expected_loss = 0.0
    for raw in result.batch.examples:
        row = checked_json(raw, RECORD_LIMIT)
        for y in row["label_vector"]:
            expected_loss += 0.25 - 0.25 * y + math.log1p(math.exp(-0.25))
    if loss != expected_loss / 300:
        fail("RESULT_DIAGNOSTIC_BINDING")
    return obj
