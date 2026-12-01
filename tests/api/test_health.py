from __future__ import annotations

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.exc import SQLAlchemyError


@pytest.mark.asyncio
async def test_health_reports_fixture_profile_and_database(
    client: AsyncClient,
) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "profile": "local_fixture",
        "database": "ok",
    }
    assert "api.db" not in response.text


@pytest.mark.asyncio
async def test_health_hides_database_failure_details(
    client: AsyncClient,
    app: FastAPI,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def unavailable_ping() -> None:
        raise SQLAlchemyError("SELECT failed at C:/secret/api.db")

    monkeypatch.setattr(app.state.database, "ping", unavailable_ping)

    response = await client.get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "database health check failed",
        }
    }
    assert "SELECT" not in response.text
    assert "api.db" not in response.text
