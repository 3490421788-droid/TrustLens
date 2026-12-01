from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from services.api.app import create_app
from services.api.config import ApiSettings
from services.api.database import Database
from src.schemas import Case


@pytest_asyncio.fixture
async def database(tmp_path: Path) -> AsyncIterator[Database]:
    test_database = Database(
        f"sqlite+aiosqlite:///{(tmp_path / 'repository.db').as_posix()}"
    )
    await test_database.create_schema()
    try:
        yield test_database
    finally:
        await test_database.dispose()


@pytest.fixture
def valid_case() -> Case:
    return Case.model_validate(
        {
            "schema_version": "1.0",
            "case_id": "sample_0001",
            "source_type": "dataset_folder",
            "post": {
                "content": "连续使用7天，细纹全部消失……",
                "images": [
                    {
                        "image_id": "img_01",
                        "path": "post/image_1.jpg",
                        "role": "before",
                        "sha256": "a" * 64,
                    },
                    {
                        "image_id": "img_02",
                        "path": "post/image_2.jpg",
                        "role": "after",
                        "sha256": "b" * 64,
                    },
                ],
            },
            "comments": [],
            "metadata": {
                "platform": "synthetic",
                "product_name": None,
                "ingested_at": "2026-08-04T12:00:00+08:00",
            },
        }
    )


@pytest_asyncio.fixture
async def app(tmp_path: Path, data_root: Path) -> AsyncIterator[FastAPI]:
    settings = ApiSettings(
        database_url=f"sqlite+aiosqlite:///{(tmp_path / 'api.db').as_posix()}",
        runtime_profile="local_fixture",
        data_root=data_root,
        upload_max_image_pixels=1_024,
    )
    test_app = create_app(settings)
    async with test_app.router.lifespan_context(test_app):
        yield test_app


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    root = tmp_path / "cases"
    root.mkdir()
    return root


@pytest_asyncio.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
