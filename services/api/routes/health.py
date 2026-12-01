"""服务和数据库健康检查。"""

from typing import Literal

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from services.api.errors import ApiError

router = APIRouter()


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    profile: Literal["local_fixture", "local_fallback"]
    database: Literal["ok"]


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    try:
        await request.app.state.database.ping()
    except SQLAlchemyError as exc:
        raise ApiError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "DATABASE_UNAVAILABLE",
            "database health check failed",
        ) from exc
    return HealthResponse(
        status="ok",
        profile=request.app.state.settings.runtime_profile,
        database="ok",
    )
