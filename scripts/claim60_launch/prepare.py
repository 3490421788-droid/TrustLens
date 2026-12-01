"""Execute only fixed public synthetic modules and invented 60-row inputs."""

from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import json
import math
import subprocess
import sys
import types
import uuid
from contextlib import contextmanager
from pathlib import Path

from .train import LABELS, StepOutput, digest, encode, train_memory

PARENT = "ffb908989ebaf7e334b3fe93c4b85da56fcf5b3a"
P3 = "572df4457b3a57a201e1c12a755d57f56762790d"
REPO = Path(__file__).resolve().parents[2]
P3_MODULES = (
    "claim_type_60_label_use_core_v1",
    "claim_type_60_consumer_contract_v1",
    "claim_type_60_execution_gate_v1",
    "claim_type_60_consumer_v1",
    "claim_type_60_owned_input_contract_v1",
    "claim_type_60_owned_input_gate_v1",
    "launch_claim_type_60_owned_input_v1",
    "claim_type_60_pair_adapter_contract_v2",
    "claim_type_60_pair_adapter_evidence_v2",
    "claim_type_60_pair_adapter_gate_v2",
    "consume_claim_type_60_pair_adapter_v2",
)


class PublicGit:
    def __init__(self, repo=REPO):
        self.repo, self.cache = repo, {}

    def read(self, ref, path):
        key = (ref, path)
        if key not in self.cache:
            self.cache[key] = subprocess.run(
                ["git", "--no-lazy-fetch", "show", ref + ":" + path],
                cwd=self.repo,
                capture_output=True,
                check=True,
                timeout=20,
            ).stdout
        return self.cache[key]

    def identities(self):
        return [
            {"commit": ref, "path": path, "bytes": len(raw), "sha256": digest(raw)}
            for (ref, path), raw in sorted(self.cache.items())
        ]


class _MemoryModules(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, prefix, sources, ref):
        self.prefix, self.sources, self.ref = prefix, sources, ref

    def find_spec(self, fullname, path=None, target=None):
        if (
            fullname.startswith(self.prefix + ".")
            and fullname.rsplit(".", 1)[1] in self.sources
        ):
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        name = module.__name__.rsplit(".", 1)[1]
        # Import fixed reviewed P3 source in its own namespace, preserving C2 versions.
        exec(  # noqa: S102
            compile(
                self.sources[name],
                "fixed-public/" + self.ref + "/scripts/" + name + ".py",
                "exec",
            ),
            module.__dict__,
        )


@contextmanager
def p3_namespace(reader, *, ref=P3, modules=P3_MODULES):
    # Same-name C2 modules in the P3 and P4 trees deliberately remain separate.
    prefix = "_claim60_p3_" + uuid.uuid4().hex
    package = types.ModuleType(prefix)
    package.__path__ = []
    sources = {name: reader.read(ref, "scripts/" + name + ".py") for name in modules}
    finder = _MemoryModules(prefix, sources, ref)
    sys.modules[prefix] = package
    sys.meta_path.insert(0, finder)
    try:
        yield lambda name: importlib.import_module(prefix + "." + name)
    finally:
        sys.meta_path.remove(finder)
        for name in tuple(sys.modules):
            if name == prefix or name.startswith(prefix + "."):
                del sys.modules[name]


def invented_rows():
    rows = []
    for ordinal in range(1, 61):
        text = f"P2_INVENTED_{ordinal:03d}_中文🙂e\u0301\u2028\n行"
        labels = (
            list(reversed(LABELS))
            if ordinal == 1
            else ([LABELS[ordinal % 5]] if ordinal % 6 else [])
        )
        rows.append(
            {
                "sample_id": f"synthetic_p2_alias_{61 - ordinal:03d}",
                "group_id": f"fixture_group_{ordinal // 6}",
                "text": text,
                "text_sha256": digest(text.encode()),
                "target": {"start": 0, "end": len(text)},
                "proposed_labels": labels,
                "approved_labels": None,
                "review_status": "draft",
                "created_by_role": "synthetic_fixture_author",
                "reviewed_by_role": None,
                "approved_at": None,
                "dataset_version": "claim_type_development_pipeline_smoke_2026-09-15_v3",
                "dataset_role": "development_pipeline_smoke",
                "development_partition": "development",
                "split_proposal": None,
                "split_frozen": False,
                "template_family_id": "synthetic_fixture_recipe",
                "source": {
                    "source_type": "team_created_ai_assisted_synthetic_text",
                    "generation_tool": "synthetic_fixture",
                    "exact_model_id": None,
                    "exact_model_id_status": "synthetic_only",
                    "recipe_version": "synthetic_recipe",
                    "external_text_copied": False,
                    "human_responsibility": "synthetic_test_only",
                },
                "license_or_permission": {
                    "status": "synthetic_fixture",
                    "basis": "synthetic_only",
                    "allowed_uses": [
                        "internal_supervised_training_pipeline_smoke_after_independent_approval"
                    ],
                    "public_redistribution": False,
                    "synthetic_disclosure_required": True,
                },
                "training_authorized": False,
                "factual_truth_label": None,
            }
        )
    return rows


def make_projection(reader):
    with p3_namespace(reader) as module:
        c = module("claim_type_60_pair_adapter_contract_v2")
        p2 = module("claim_type_60_owned_input_contract_v1")
        entry = module("consume_claim_type_60_pair_adapter_v2")
        public = {
            p: reader.read(c.DEPENDENCIES["p2_product"], p) for p in c.PUBLIC_IDENTITIES
        }
        reviews = {k: reader.read(v[0], v[1]) for k, v in c.REVIEWS.items()}
        rows = invented_rows()
        source = b"".join(c.canonical(row) for row in rows)
        mapping = c.mapping_for(rows)
        scaffold = c.schema_scaffold(c.strict(public[c.SCHEMA_PATH]))
        record = c.canonical(
            dict(
                scaffold,
                mapping=mapping,
                mapping_sha256=digest(
                    b"trustlens.claim60.mapping.v1\x00" + c.canonical(mapping)
                ),
            )
        )
        pair = p2.SyntheticOwnedClaim60Pair(
            source,
            record,
            public[c.SCHEMA_PATH],
            {p: public[p] for p in p2.PUBLIC_IDENTITIES},
            {k: reviews[k] for k in p2.REVIEWS},
            p2.identity(source),
            p2.identity(record),
        )
        chain = {
            k: reader.read(P3, "scripts/" + n + ".py")
            for k, n in (
                ("contract", "claim_type_60_pair_adapter_contract_v2"),
                ("evidence", "claim_type_60_pair_adapter_evidence_v2"),
                ("gate", "claim_type_60_pair_adapter_gate_v2"),
            )
        }
        batch = entry.consume_synthetic_pair_v2(
            pair,
            public_bytes=public,
            review_bytes=reviews,
            evidence_bytes=c.binding_bytes(pair, public, reviews),
            chain_bytes=chain,
        )
        return c.project_synthetic_batch_v2(batch)


class FakeTrainingRuntime:
    """Wrap the reviewed FakeProjectionRuntime; this has no model weights."""

    def __init__(self, *, logit=0.25, fail_stage=None):
        from scripts.claim_type_60_projection_backend_v2 import FakeProjectionRuntime

        self.inner = FakeProjectionRuntime(logit=logit, fail_stage=fail_stage)

    def forward(self, rows):
        logits = self.inner.forward(rows)
        total = sum(
            max(x, 0) - x * y + math.log1p(math.exp(-abs(x)))
            for row, values in zip(rows, logits, strict=True)
            for x, y in zip(values, row["label_vector"], strict=True)
        )
        return StepOutput(logits, total / (len(rows) * 5))

    def backward(self, output):
        self.inner.backward(output.loss)

    def step(self):
        self.inner.step()

    def checkpoint(self):
        return encode(
            {
                "format": "claim60.synthetic.runtime-state.v1",
                "model_weights": False,
                "logit": self.inner.logit,
                "steps": self.inner.steps,
                "backwards": self.inner.backwards,
                "ordinals": self.inner.ordinals,
                "events": self.inner.events,
            }
        )

    @staticmethod
    def restore(raw):
        value = json.loads(raw)
        if (
            value.get("format") != "claim60.synthetic.runtime-state.v1"
            or value.get("model_weights") is not False
        ):
            raise ValueError("not a synthetic checkpoint")
        runtime = FakeTrainingRuntime(logit=value["logit"])
        for name in ("steps", "backwards", "ordinals", "events"):
            setattr(runtime.inner, name, value[name])
        if runtime.checkpoint() != raw:
            raise ValueError("checkpoint is not canonical")
        return runtime


def run_synthetic(reader=None, *, fail_stage=None):
    from scripts import claim_type_60_model_owned_contract_v1 as p4
    from scripts import claim_type_60_projection_training_contract_v2 as c
    from scripts import load_claim_type_60_model_owned_cpu_v1 as loader

    reader = PublicGit() if reader is None else reader
    static = {key: reader.read(key[1], key[2]) for key in c.STATIC_IDENTITIES}
    projection = make_projection(reader)
    batch = c.make_synthetic_batch(projection, static)
    c.validate_batch(batch)
    model = p4.OwnedSyntheticModelBytes(
        p4.FIXTURE_VALUES,
        p4.FIXTURE_IDENTITIES,
        {
            k[2]: raw
            for k, raw in static.items()
            if k[0] == "P4" and k[2] in p4.PUBLIC_IDENTITIES
        },
        {name: static[key] for name, key in c.P4_REVIEW_KEYS.items()},
    )
    decoder = p4.FakeDecoder()
    loaded = loader.load_synthetic_model_owned(
        model,
        decoder=decoder,
        chain_bytes={
            name: reader.read(c.P4_REF, "scripts/" + file + ".py")
            for name, file in (
                ("contract", "claim_type_60_model_owned_contract_v1"),
                ("gate", "claim_type_60_model_owned_gate_v1"),
                ("reader", "read_claim_type_60_model_owned_v1"),
            )
        },
    )
    p4.validate_fake_loaded(loaded)
    runtime = FakeTrainingRuntime(fail_stage=fail_stage)
    examples = tuple(c.checked_json(raw, c.RECORD_LIMIT) for raw in batch.examples)
    summary, checkpoint = train_memory(examples, runtime)
    restored = runtime.restore(checkpoint)
    if restored.checkpoint() != checkpoint or len(decoder.events) != 10:
        raise ValueError("synthetic model/checkpoint roundtrip failed")
    summary.update(
        {
            "mode": "synthetic",
            "model_training_performed": False,
            "real_model_loaded": False,
            "decoder_members": len(decoder.events),
            "runtime_events": len(runtime.inner.events),
            "projection_sha256": digest(projection),
            "checkpoint_roundtrip": True,
            "stages": [
                "P2_pair",
                "C2_consumer",
                "P3_projection",
                "P5_batch",
                "P4_fake_decode",
                "forward_backward_step",
                "checkpoint_export_restore",
            ],
            "public_inputs": reader.identities(),
        }
    )
    return summary, checkpoint
