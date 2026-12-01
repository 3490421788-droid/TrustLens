from __future__ import annotations

import pytest

from services.api.database import Database
from services.api.repositories import (
    CaseAlreadyExistsError,
    create_case,
    get_case,
)
from src.schemas import Case


@pytest.mark.asyncio
async def test_case_round_trips_across_sessions(
    database: Database,
    valid_case: Case,
) -> None:
    async with database.session_factory() as session:
        await create_case(session, valid_case)
        await session.commit()

    async with database.session_factory() as session:
        loaded = await get_case(session, valid_case.case_id)

    assert loaded == valid_case


@pytest.mark.asyncio
async def test_duplicate_case_does_not_replace_existing_snapshot(
    database: Database,
    valid_case: Case,
) -> None:
    async with database.session_factory() as session:
        await create_case(session, valid_case)
        await session.commit()

    replacement = valid_case.model_copy(
        update={"source_type": "replacement_must_not_win"}
    )
    async with database.session_factory() as session:
        with pytest.raises(
            CaseAlreadyExistsError,
            match="case sample_0001 already exists",
        ):
            await create_case(session, replacement)
        await session.rollback()

    async with database.session_factory() as session:
        loaded = await get_case(session, valid_case.case_id)

    assert loaded == valid_case
