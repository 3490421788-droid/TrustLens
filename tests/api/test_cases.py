from __future__ import annotations

import pytest
from httpx import AsyncClient

from src.schemas import Case


@pytest.mark.asyncio
async def test_create_then_read_case(
    client: AsyncClient,
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")

    created = await client.post("/api/cases", json=payload)
    loaded = await client.get(f"/api/cases/{valid_case.case_id}")

    assert created.status_code == 201
    assert created.json() == payload
    assert loaded.status_code == 200
    assert loaded.json() == payload


@pytest.mark.asyncio
async def test_duplicate_case_returns_stable_conflict(
    client: AsyncClient,
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")
    assert (await client.post("/api/cases", json=payload)).status_code == 201

    response = await client.post("/api/cases", json=payload)

    assert response.status_code == 409
    assert response.json() == {
        "error": {
            "code": "CASE_ALREADY_EXISTS",
            "message": "case sample_0001 already exists",
        }
    }


@pytest.mark.asyncio
async def test_missing_case_returns_stable_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/cases/missing_case")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "CASE_NOT_FOUND",
            "message": "case missing_case was not found",
        }
    }


@pytest.mark.asyncio
async def test_unknown_case_field_uses_fastapi_validation_error(
    client: AsyncClient,
    valid_case: Case,
) -> None:
    payload = valid_case.model_dump(mode="json")
    payload["unexpected"] = True

    response = await client.post("/api/cases", json=payload)

    assert response.status_code == 422
    body = response.json()
    assert "detail" in body
    assert "error" not in body
