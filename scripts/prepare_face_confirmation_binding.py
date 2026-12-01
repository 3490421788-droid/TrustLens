"""Bind user confirmations to verified photos without changing pixels or admission."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from scripts.serve_private_face_confirmation import inventory


def bind(groups: list[dict], assets: dict[str, Path], answers: dict) -> dict:
    """Require full coverage; treat unknown people as unresolved, not distinct."""
    if set(answers) != {group["id"] for group in groups}:
        raise ValueError("CONFIRMATION_GROUP_COVERAGE_MISMATCH")
    codes: dict[str, str] = {}
    rows = []
    for group in groups:
        answer = answers[group["id"]]
        if set(answer) != {"person_code", "privacy_decision", "notes"} or any(
            not isinstance(value, str) for value in answer.values()
        ):
            raise ValueError("CONFIRMATION_FORMAT_INVALID")
        code = answer["person_code"].strip()
        decision = answer["privacy_decision"]
        notes = answer["notes"].strip()
        if not code or decision not in {"keep", "redact", "exclude", "unknown"}:
            raise ValueError("CONFIRMATION_INCOMPLETE")
        if decision == "redact" and not notes:
            raise ValueError("REDACTION_SCOPE_MISSING")
        unresolved = code.lower() in {"未知", "不知道", "无法确认", "unknown"}
        person_group = None
        if not unresolved:
            person_group = codes.setdefault(
                code, f"confirmed_person_{len(codes) + 1:03d}"
            )
        rows.append(
            {
                "source_group": group["id"],
                "batch": group["batch"],
                "user_person_code": code,
                "person_group": person_group,
                "identity_status": "unresolved" if unresolved else "user_declared",
                "privacy_decision": decision,
                "user_scope_verbatim": notes,
                "processing_status": "pending_derivative"
                if decision == "redact"
                else "user_declared_only",
                "images": [
                    {
                        "number": image["number"],
                        "display_sha256": hashlib.sha256(
                            assets[image["url"]].read_bytes()
                        ).hexdigest(),
                        "display_path": str(assets[image["url"]]),
                        "description": image["description"],
                        "scope_status": "group_scope_requires_per_image_review"
                        if decision == "redact"
                        else "user_declared_only",
                    }
                    for image in group["images"]
                ],
            }
        )
    return {
        "schema_version": "face_confirmation_binding_v1",
        "formal_admission": False,
        "split_frozen": False,
        "independent_identity_verification": False,
        "groups": rows,
        "counts": {
            "source_groups": len(rows),
            "display_images": sum(len(row["images"]) for row in rows),
            "user_declared_person_groups": len(codes),
            "unresolved_groups": sum(row["person_group"] is None for row in rows),
            "redaction_groups": sum(
                row["privacy_decision"] == "redact" for row in rows
            ),
            "redaction_images": sum(
                len(row["images"])
                for row in rows
                if row["privacy_decision"] == "redact"
            ),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, required=True)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    private = args.private_root.resolve()
    source, output = args.answers.resolve(), args.output.resolve()
    if not source.is_relative_to(private) or not output.is_relative_to(private):
        raise ValueError("PATH_MUST_BE_PRIVATE")
    raw = source.read_bytes()
    document = json.loads(raw)
    if document.get("schema_version") != "user_face_confirmation_v1":
        raise ValueError("UNKNOWN_SCHEMA")
    groups, assets = inventory(private)
    result = bind(groups, assets, document["answers"])
    result["confirmation_file"] = str(source)
    result["confirmation_sha256"] = hashlib.sha256(raw).hexdigest()
    output.mkdir(parents=True, exist_ok=False)
    data = json.dumps(result, ensure_ascii=False, indent=2).encode("utf-8")
    (output / "binding.json").write_bytes(data)
    print(
        json.dumps(
            {
                "counts": result["counts"],
                "binding_sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    )


if __name__ == "__main__":
    main()
