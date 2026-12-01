from __future__ import annotations

import json
from pathlib import Path

from scripts.export_openapi import DEFAULT_OUTPUT, export_openapi
from services.api.app import create_app


def test_export_openapi_writes_current_schema_deterministically(tmp_path: Path) -> None:
    destination = tmp_path / "openapi.json"

    export_openapi(destination)

    exported = json.loads(destination.read_text(encoding="utf-8"))
    assert exported == create_app().openapi()
    exported_bytes = destination.read_bytes()
    assert exported_bytes.endswith(b"\n")
    assert b"\r\n" not in exported_bytes


def test_committed_frontend_openapi_matches_current_api() -> None:
    committed = json.loads(DEFAULT_OUTPUT.read_text(encoding="utf-8"))

    assert committed == create_app().openapi()
