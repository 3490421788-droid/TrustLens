"""TrustLens FastAPI 应用工厂。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.demo.replay import ReplayCatalog

from .config import ApiSettings
from .database import Database
from .dataset_files import DatasetFiles
from .errors import ApiError, api_error_handler
from .real_analysis import AnalysisRunner, RealAnalysisRunner
from .routes import cases, health, replays, runs


def create_app(
    settings: ApiSettings | None = None,
    *,
    real_analysis_runner: AnalysisRunner | None = None,
) -> FastAPI:
    resolved = settings or ApiSettings()
    database = Database(resolved.database_url)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved
        application.state.database = database
        application.state.real_analysis_runner = (
            real_analysis_runner or RealAnalysisRunner(resolved)
        )
        application.state.replay_catalog = ReplayCatalog.from_root(resolved.replay_root)
        await database.create_schema()
        try:
            yield
        finally:
            await database.dispose()

    application = FastAPI(
        title="TrustLens API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.add_exception_handler(ApiError, api_error_handler)
    application.include_router(health.router)
    application.include_router(cases.router)
    application.include_router(runs.router)
    application.include_router(replays.router)
    application.mount(
        "/dataset",
        DatasetFiles(directory=str(resolved.data_root), check_dir=False),
        name="dataset",
    )
    return application


app = create_app()
