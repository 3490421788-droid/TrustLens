"""P5 formal entry is unconditionally closed."""

from __future__ import annotations

import sys

CONTRACT_RAW_IDENTITY = (
    37672,
    "dd420df8cc5cbcb897b5689955d58c534fbb9a0abaa05f734f1e57cc72f41f45",
)
PROJECTION_TRAINING_PERMIT = None
TRUSTED_PROJECTION_AUTHORITY = None
PROJECTION_BYTE_REVIEW = None


class ProjectionAuthorizationError(ValueError):
    pass


def require_projection_training_authorized():
    raise ProjectionAuthorizationError("P5_PROJECTION_TRAINING_NOT_AUTHORIZED")


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if type(args) is not list or any(type(x) is not str for x in args):
        return 2
    if args == ["--help"]:
        print("P5 closed synthetic protocol; no execution options")
        return 0
    if args:
        return 2
    try:
        require_projection_training_authorized()
    except ProjectionAuthorizationError as exc:
        print(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
