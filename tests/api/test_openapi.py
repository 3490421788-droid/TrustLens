from __future__ import annotations

from fastapi import FastAPI

from src.schemas import Evidence


def test_openapi_exposes_the_snapshot_api_paths(app: FastAPI) -> None:
    schema = app.openapi()

    assert set(schema["paths"]) == {
        "/health",
        "/api/cases",
        "/api/cases/upload",
        "/api/cases/{case_id}",
        "/api/cases/{case_id}/analyze",
        "/api/runs/{run_id}",
        "/api/runs/{run_id}/evidence",
        "/api/runs/{run_id}/artifacts/{evidence_id}/{artifact_id}",
        "/api/runs/{run_id}/report",
        "/api/replays",
        "/api/replays/{run_id}",
        "/api/replays/{run_id}/artifacts/{evidence_id}/{artifact_id}",
    }
    assert set(schema["paths"]["/health"]) == {"get"}
    assert set(schema["paths"]["/api/cases"]) == {"post"}
    assert set(schema["paths"]["/api/cases/upload"]) == {"post"}
    assert set(schema["paths"]["/api/cases/{case_id}"]) == {"get"}
    assert set(schema["paths"]["/api/cases/{case_id}/analyze"]) == {"post"}
    assert set(schema["paths"]["/api/runs/{run_id}"]) == {"get"}
    assert set(schema["paths"]["/api/runs/{run_id}/report"]) == {"get"}
    assert set(schema["paths"]["/api/replays"]) == {"get"}
    assert set(schema["paths"]["/api/replays/{run_id}"]) == {"get"}
    assert set(
        schema["paths"]["/api/replays/{run_id}/artifacts/{evidence_id}/{artifact_id}"]
    ) == {"get"}


def test_openapi_reuses_shared_contract_models(app: FastAPI) -> None:
    components = app.openapi()["components"]["schemas"]

    assert {"Case", "Run", "Report"} <= set(components)
    assert Evidence.model_json_schema()["properties"]["schema_version"]["const"] == (
        "1.1"
    )
