"""Stage C execution boundary: there is no production ALLOW branch."""

from __future__ import annotations

import json
import sys

RECORD_RAW_ANCHOR = None
EXECUTION_APPROVAL_ANCHOR = None
# Downstream binding only; finalized after the contract's UTF8/LF bytes.
CONTRACT_RAW_IDENTITY = (
    4052,
    "577239c2e569358afd3f3802a791945aa0c66920a657b6d3849764d2588b9bf3",
)


class Claim60ExecutionDenied(RuntimeError):
    """Fixed denial without caller data, machine paths or authority objects."""


def require_execution_authorized(*, request=None):
    # Do not inspect request, caller/env flags, anchors, paths or dependencies.
    raise Claim60ExecutionDenied("CLAIM60_EXECUTION_NOT_AUTHORIZED")


def _parse_cli(argv):
    # Lexical tokens only: no path normalization, locale/env, metadata or I/O.
    tokens = sys.argv[1:] if argv is None else argv
    if type(tokens) not in (list, tuple) or any(type(x) is not str for x in tokens):
        raise ValueError("CLAIM60_ARGUMENTS_INVALID")
    if list(tokens) == ["--help"]:
        return None
    if len(tokens) % 2:
        raise ValueError("CLAIM60_ARGUMENTS_INVALID")
    allowed = {
        "--source",
        "--record",
        "--repo-root",
        "--model-root",
        "--output",
        "--attempt",
    }
    result = {}
    for flag, value in zip(tokens[::2], tokens[1::2], strict=True):
        if (
            flag not in allowed
            or flag[2:].replace("-", "_") in result
            or value.startswith("--")
        ):
            raise ValueError("CLAIM60_ARGUMENTS_INVALID")
        result[flag[2:].replace("-", "_")] = value
    return result


def _print_denial():
    print(
        json.dumps(
            {
                "status": "DENIED",
                "failure_code": "CLAIM60_EXECUTION_NOT_AUTHORIZED",
                "production_execution_authorized": False,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    )


def main(argv=None):
    try:
        args = _parse_cli(argv)
    except ValueError:
        print(
            json.dumps(
                {
                    "status": "ARGUMENT_ERROR",
                    "failure_code": "CLAIM60_ARGUMENTS_INVALID",
                    "production_execution_authorized": False,
                },
                separators=(",", ":"),
            )
        )
        return 2
    if args is None:
        print(
            "usage: claim60 [--source TEXT] [--record TEXT] [--repo-root TEXT] [--model-root TEXT] [--output TEXT] [--attempt TEXT]"
        )
        return 0
    try:
        require_execution_authorized()
    except Claim60ExecutionDenied:
        _print_denial()
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
