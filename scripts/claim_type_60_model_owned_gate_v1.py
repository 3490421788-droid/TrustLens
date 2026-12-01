"""Independent unconditional model read and load denials."""

from __future__ import annotations

MODEL_READ_PERMIT = None
MODEL_LOAD_PERMIT = None
REAL_DECODE_POLICY = None
CONTRACT_RAW_IDENTITY = (
    9636,
    "b3ee11b8e3e6a1593850e7db9eed7c242cb0cd6a10211f94cbe1c927e093c973",
)


class ModelAccessDenied(PermissionError):
    pass


def require_model_read_authorized(*untrusted_args, **untrusted_kwargs):
    raise ModelAccessDenied("P4_MODEL_READ_NOT_AUTHORIZED")


def require_model_load_authorized(*untrusted_args, **untrusted_kwargs):
    raise ModelAccessDenied("P4_MODEL_LOAD_NOT_AUTHORIZED")


def main(argv=None):
    import sys

    tokens = sys.argv[1:] if argv is None else argv
    if type(tokens) not in (tuple, list) or any(type(x) is not str for x in tokens):
        return 2
    if list(tokens) == ["--help"]:
        print("usage: claim60-model-owned (default closed)")
        return 0
    if tokens:
        return 2
    print("P4_MODEL_ACCESS_NOT_AUTHORIZED")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
