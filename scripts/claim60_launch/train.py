"""Memory-only five-label loop shared by fake and future model adapters."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any, Protocol

LABELS = ("efficacy", "absolute", "time_bound", "medical", "endorsement")


def encode(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class StepOutput:
    logits: tuple[tuple[float, ...], ...]
    loss: float
    backward_context: Any = None


class Runtime(Protocol):
    def forward(self, rows: tuple[dict, ...]) -> StepOutput: ...
    def backward(self, output: StepOutput) -> None: ...
    def step(self) -> None: ...
    def checkpoint(self) -> bytes: ...


class TrainingFailure(RuntimeError):
    def __init__(self, stage, completed_steps, cause):
        super().__init__(f"{stage} failed after {completed_steps} completed steps")
        self.stage, self.completed_steps, self.cause = stage, completed_steps, cause


def validate_examples(examples):
    if type(examples) is not tuple or len(examples) != 60:
        raise ValueError("expected all 60 examples in source order")
    seen = set()
    for ordinal, row in enumerate(examples, 1):
        if (
            type(row) is not dict
            or type(row.get("ordinal")) is not int
            or row["ordinal"] != ordinal
        ):
            raise ValueError("invalid ordinal")
        sid, text, vector = (
            row.get("sample_id"),
            row.get("text"),
            row.get("label_vector"),
        )
        if type(sid) is not str or not sid or sid in seen:
            raise ValueError("invalid sample ID")
        seen.add(sid)
        if (
            type(text) is not str
            or not text
            or digest(text.encode()) != row.get("text_sha256")
        ):
            raise ValueError("text identity mismatch")
        if row.get("target") != {"start": 0, "end": len(text)}:
            raise ValueError("target must cover the complete Unicode text")
        labels = row.get("proposed_labels")
        if (
            type(labels) is not list
            or any(type(x) is not str or x not in LABELS for x in labels)
            or len(set(labels)) != len(labels)
        ):
            raise ValueError("invalid labels")
        if (
            type(vector) is not list
            or len(vector) != 5
            or any(type(x) is not int or x not in (0, 1) for x in vector)
        ):
            raise ValueError("invalid five-label target")
        if vector != [int(label in labels) for label in LABELS]:
            raise ValueError("target label order mismatch")
    # Copy once: later mutation of caller dictionaries cannot change scheduled data.
    return tuple(json.loads(encode(row)) for row in examples)


def train_memory(examples, runtime: Runtime, *, epochs=1, batch_size=8):
    rows = validate_examples(examples)
    if (
        type(epochs) is not int
        or not 1 <= epochs <= 10
        or type(batch_size) is not int
        or not 1 <= batch_size <= 60
    ):
        raise ValueError("invalid smoke schedule")
    completed, batch_sizes, ordinals, weighted_loss = 0, [], [], 0.0
    stage = "forward"
    try:
        for _ in range(epochs):
            for start in range(0, 60, batch_size):
                chunk = rows[start : start + batch_size]
                stage = "forward"
                output = runtime.forward(chunk)
                if (
                    type(output) is not StepOutput
                    or type(output.loss) is not float
                    or not math.isfinite(output.loss)
                ):
                    raise ValueError("nonfinite or invalid loss")
                if type(output.logits) is not tuple or len(output.logits) != len(chunk):
                    raise ValueError("logits batch shape mismatch")
                for values in output.logits:
                    if (
                        type(values) is not tuple
                        or len(values) != 5
                        or any(
                            type(x) not in (float, int) or not math.isfinite(x)
                            for x in values
                        )
                    ):
                        raise ValueError(
                            "logits must have shape [batch,5] and be finite"
                        )
                stage = "backward"
                runtime.backward(output)
                stage = "optimizer_step"
                runtime.step()
                completed += 1
                batch_sizes.append(len(chunk))
                ordinals.extend(row["ordinal"] for row in chunk)
                weighted_loss += output.loss * len(chunk)
        stage = "checkpoint_export"
        payload = runtime.checkpoint()
        if type(payload) is not bytes or not payload:
            raise ValueError("runtime must export nonempty checkpoint bytes")
    except Exception as exc:
        raise TrainingFailure(stage, completed, exc) from exc
    summary = {
        "data_role": "development_pipeline_smoke",
        "formal_metrics": False,
        "samples": 60,
        "epochs": epochs,
        "batch_sizes": batch_sizes,
        "optimizer_steps": completed,
        "ordinals": ordinals,
        "label_order": list(LABELS),
        "diagnostic_mean_loss": weighted_loss / (60 * epochs),
        "examples_sha256": digest(encode(rows)),
        "checkpoint": {"bytes": len(payload), "sha256": digest(payload)},
    }
    return summary, payload


def verify_checkpoint(payload, summary):
    if type(payload) is not bytes or summary["checkpoint"] != {
        "bytes": len(payload),
        "sha256": digest(payload),
    }:
        raise ValueError("checkpoint readback mismatch")
    return payload
