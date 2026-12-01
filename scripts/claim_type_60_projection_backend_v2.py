"""P5 fake memory scheduler. It does not import real training libraries."""

from __future__ import annotations

import hashlib
import math

if __package__:
    from . import claim_type_60_projection_training_gate_v2 as gate
else:
    import claim_type_60_projection_training_gate_v2 as gate
CONTRACT_RAW_IDENTITY = (
    37672,
    "dd420df8cc5cbcb897b5689955d58c534fbb9a0abaa05f734f1e57cc72f41f45",
)
GATE_RAW_IDENTITY = (
    1005,
    "2fb200ff04d6267b43b56cac6b94cb42de125585879b897dc3fba9deb9e73c31",
)


def train_projection(*args, **untrusted):
    gate.require_projection_training_authorized()


def verify_chain(raws):
    from . import claim_type_60_projection_training_contract_v2 as c

    if (
        type(raws) is not dict
        or any(type(k) is not str for k in raws)
        or set(raws) != {"contract", "gate"}
    ):
        c.fail("CHAIN_FIELDS")
    copy = dict(raws)
    for key, wanted in (
        ("contract", CONTRACT_RAW_IDENTITY),
        ("gate", GATE_RAW_IDENTITY),
    ):
        if (
            type(copy[key]) is not bytes
            or (len(copy[key]), hashlib.sha256(copy[key]).hexdigest()) != wanted
        ):
            c.fail("CHAIN_RAW")
    return copy


class FakeProjectionRuntime:
    __slots__ = ("backwards", "events", "fail_stage", "logit", "ordinals", "steps")

    def __init__(self, *, logit=0.25, fail_stage=None):
        self.logit, self.fail_stage = logit, fail_stage
        self.events, self.ordinals = [], []
        self.backwards, self.steps = 0, 0

    def event(self, name):
        from . import claim_type_60_projection_training_contract_v2 as c

        self.events.append(name)
        if name == self.fail_stage:
            c.fail("FAKE_STAGE_FAILED")

    def forward(self, rows):
        self.event("synthetic_fake_forward")
        self.ordinals.extend(row["ordinal"] for row in rows)
        return tuple((self.logit,) * 5 for _ in rows)

    def backward(self, loss):
        self.event("synthetic_fake_backward")
        self.backwards += 1

    def step(self):
        self.event("synthetic_fake_step")
        self.steps += 1


def run_synthetic_projection(batch, model, runtime, *, chain_bytes, decoder):
    verify_chain(chain_bytes)
    from . import claim_type_60_projection_training_contract_v2 as c

    c.validate_batch(batch)
    # Deferred local fixed P4 imports only, after all P5 input/raw validation.
    from . import claim_type_60_model_owned_contract_v1 as p4
    from . import load_claim_type_60_model_owned_cpu_v1 as loader

    if (
        type(model) is not p4.OwnedSyntheticModelBytes
        or type(decoder) is not p4.FakeDecoder
    ):
        c.fail("MODEL_TYPE")
    p4.validate_owned(model)
    if type(runtime) is not FakeProjectionRuntime:
        c.fail("RUNTIME_TYPE")
    if (
        type(runtime.events) is not list
        or type(runtime.ordinals) is not list
        or type(runtime.steps) is not int
        or type(runtime.backwards) is not int
        or runtime.events
        or runtime.ordinals
        or runtime.steps
        or runtime.backwards
    ):
        c.fail("RUNTIME_REUSE")
    if runtime.fail_stage is not None and (
        type(runtime.fail_stage) is not str
        or runtime.fail_stage
        not in (
            "synthetic_fake_forward",
            "synthetic_fake_backward",
            "synthetic_fake_step",
        )
    ):
        c.fail("RUNTIME_FAILURE_TYPE")
    if type(runtime.logit) not in (int, float) or not math.isfinite(runtime.logit):
        c.fail("NONFINITE")
    frozen = c.snapshots(batch.static_bytes)
    expected_public = {
        key[2]: raw
        for key, raw in frozen.items()
        if key[0] == "P4" and key[2] in p4.PUBLIC_IDENTITIES
    }
    expected_reviews = {name: frozen[key] for name, key in c.P4_REVIEW_KEYS.items()}
    if any(model.public_bytes[k] != v for k, v in expected_public.items()) or any(
        model.review_bytes[k] != v for k, v in expected_reviews.items()
    ):
        c.fail("MODEL_STATIC_BINDING")
    p4chain = {
        name: frozen[("P4", c.P4_REF, path)]
        for name, path in (
            ("contract", "scripts/claim_type_60_model_owned_contract_v1.py"),
            ("gate", "scripts/claim_type_60_model_owned_gate_v1.py"),
            ("reader", "scripts/read_claim_type_60_model_owned_v1.py"),
        )
    }
    loaded = loader.load_synthetic_model_owned(
        model, decoder=decoder, chain_bytes=p4chain
    )
    p4.validate_fake_loaded(loaded)
    if (
        loaded.member_identities != tuple(model.member_identities.items())
        or loaded.real_model_loaded is not False
    ):
        c.fail("LOADED_BINDING")

    def checkpoint():
        verify_chain(chain_bytes)
        c.validate_batch(batch)
        p4.validate_owned(model)
        p4.validate_fake_loaded(loaded)

    total = 0.0
    for start in range(0, 60, 8):
        checkpoint()
        rows = tuple(
            c.checked_json(raw, c.RECORD_LIMIT)
            for raw in batch.examples[start : start + 8]
        )
        logits = runtime.forward(rows)
        if type(logits) is not tuple or len(logits) != len(rows):
            c.fail("LOGITS_SHAPE")
        chunk = 0.0
        for row, values in zip(rows, logits, strict=True):
            if type(values) is not tuple or len(values) != 5:
                c.fail("LOGITS_SHAPE")
            for x, y in zip(values, row["label_vector"], strict=True):
                if type(x) not in (int, float) or not math.isfinite(x):
                    c.fail("NONFINITE")
                term = max(x, 0) - x * y + math.log1p(math.exp(-abs(x)))
                chunk += term
                total += term
        checkpoint()
        runtime.backward(chunk / (len(rows) * 5))
        checkpoint()
        runtime.step()
        checkpoint()
    if (
        type(runtime.steps) is not int
        or type(runtime.backwards) is not int
        or runtime.steps != 8
        or runtime.backwards != 8
        or type(runtime.ordinals) is not list
        or any(type(n) is not int for n in runtime.ordinals)
        or runtime.ordinals != list(range(1, 61))
        or type(runtime.events) is not list
        or any(type(s) is not str for s in runtime.events)
        or runtime.events
        != [
            s
            for _ in range(8)
            for s in (
                "synthetic_fake_forward",
                "synthetic_fake_backward",
                "synthetic_fake_step",
            )
        ]
    ):
        c.fail("SCHEDULE")
    value = c.validate_batch(batch)
    out = {
        "domain": "claim60.p5.synthetic.result.v2",
        "lineage": dict(c.LINEAGE),
        "input": {
            "projection_sha256": c.sha(batch.projection),
            "source": value["derived"]["source_identity"],
            "record": value["derived"]["record_identity"],
            "mapping_raw_sha256": value["derived"]["mapping_raw_sha256"],
            "mapping_domain_digest": value["derived"]["mapping_domain_digest"],
        },
        "model": {
            name: {"size_bytes": ident[0], "sha256": ident[1]}
            for name, ident in loaded.member_identities
        },
        "samples": 60,
        "batch_sizes": [8] * 7 + [4],
        "fake_steps": runtime.steps,
        "fake_backwards": runtime.backwards,
        "ordinals": list(runtime.ordinals),
        "fake_events": list(runtime.events),
        "diagnostic_synthetic_value": total / 300,
        "flags": dict.fromkeys(c.FLAGS, False),
        "anchors": {
            "PROJECTION_TRAINING_PERMIT": None,
            "TRUSTED_PROJECTION_AUTHORITY": None,
            "PROJECTION_BYTE_REVIEW": None,
        },
    }
    result = c.FrozenSyntheticProjectionResult(batch, c.canonical(out))
    checkpoint()
    c.validate_result(result)
    return result
