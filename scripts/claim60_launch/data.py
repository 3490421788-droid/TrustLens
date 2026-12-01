"""Prepare memory examples from the frozen development-smoke JSONL bytes."""

from .train import digest, validate_examples

SOURCE_IDENTITY = (
    94573,
    "3284b26763935c46893af6bc02fc21d1789a23628f1c130b36e79ab56bf6b140",
)


def prepare_examples(source, *, expected_identity=SOURCE_IDENTITY):
    from scripts import claim_type_60_label_use_core_v1 as core

    if type(source) is not bytes or (len(source), digest(source)) != expected_identity:
        raise ValueError("source must match the specified frozen bytes")
    derived = core._derive_mapping(source, size=len(source), digest=digest(source))
    original = [core.strict_json(line + b"\n") for line in source[:-1].split(b"\n")]
    examples = tuple(
        {**item, "text": row["text"]}
        for item, row in zip(derived["mapping"], original, strict=True)
    )
    return validate_examples(examples)
