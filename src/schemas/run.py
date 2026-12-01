"""一次分析运行及其模块状态快照。"""

from __future__ import annotations

from typing import Self

from pydantic import StrictBool, model_validator

from .common import (
    ModuleStatus,
    NonEmptyStr,
    NonNegativeInt,
    PositiveInt,
    RunStatus,
    RuntimeProfile,
    SchemaVersion,
    StrictModel,
    TimezoneAwareDatetime,
    ensure_unique,
)


class ModuleRun(StrictModel):
    module_name: NonEmptyStr
    status: ModuleStatus
    started_at: TimezoneAwareDatetime | None
    finished_at: TimezoneAwareDatetime | None
    duration_ms: NonNegativeInt | None
    retry_count: NonNegativeInt
    timeout_ms: PositiveInt
    model_profile: NonEmptyStr
    failure_code: NonEmptyStr | None
    fallback_used: StrictBool
    is_precomputed: StrictBool
    output_evidence_ids: tuple[NonEmptyStr, ...]

    @model_validator(mode="after")
    def validate_status_fields(self) -> Self:
        ensure_unique(self.output_evidence_ids, "output_evidence_ids")
        if (
            self.started_at is not None
            and self.finished_at is not None
            and self.finished_at < self.started_at
        ):
            raise ValueError("finished_at must not precede started_at")

        if self.status is ModuleStatus.QUEUED:
            if (
                any(
                    value is not None
                    for value in (self.started_at, self.finished_at, self.duration_ms)
                )
                or self.output_evidence_ids
            ):
                raise ValueError("queued module cannot contain runtime results")
        elif self.status is ModuleStatus.SKIPPED:
            if self.finished_at is not None or self.duration_ms is not None:
                raise ValueError("skipped module cannot contain finish results")
            if self.output_evidence_ids:
                raise ValueError("skipped module cannot output evidence")
        elif self.status is ModuleStatus.RUNNING:
            if self.started_at is None:
                raise ValueError("running module requires started_at")
            if self.finished_at is not None or self.duration_ms is not None:
                raise ValueError("running module cannot contain finish results")
            if self.failure_code is not None or self.output_evidence_ids:
                raise ValueError("running module cannot contain final results")
        elif self.status in {
            ModuleStatus.COMPLETED,
            ModuleStatus.FALLBACK_COMPLETED,
        }:
            if (
                self.started_at is None
                or self.finished_at is None
                or self.duration_ms is None
            ):
                raise ValueError("completed module requires start, finish and duration")
            if self.failure_code is not None:
                raise ValueError("completed module cannot contain failure_code")
            if (
                self.status is ModuleStatus.FALLBACK_COMPLETED
                and not self.fallback_used
            ):
                raise ValueError("fallback_completed module requires fallback_used")
        elif (
            self.status in {ModuleStatus.TIMED_OUT, ModuleStatus.FAILED}
            and self.failure_code is None
        ):
            raise ValueError("failed or timed_out module requires failure_code")
        return self


class Run(StrictModel):
    schema_version: SchemaVersion
    run_id: NonEmptyStr
    case_id: NonEmptyStr
    status: RunStatus
    runtime_profile: RuntimeProfile
    created_at: TimezoneAwareDatetime
    started_at: TimezoneAwareDatetime | None
    finished_at: TimezoneAwareDatetime | None
    duration_ms: NonNegativeInt | None
    modules: tuple[ModuleRun, ...]
    report_id: NonEmptyStr | None
    failure_code: NonEmptyStr | None

    @model_validator(mode="after")
    def validate_run_consistency(self) -> Self:
        ensure_unique(
            [module.module_name for module in self.modules],
            "module_name",
        )
        if self.started_at is not None and self.started_at < self.created_at:
            raise ValueError("started_at must not precede created_at")
        if (
            self.started_at is not None
            and self.finished_at is not None
            and self.finished_at < self.started_at
        ):
            raise ValueError("finished_at must not precede started_at")

        terminal = {
            RunStatus.COMPLETED,
            RunStatus.PARTIAL_FAILED,
            RunStatus.FAILED,
        }
        if self.status in terminal:
            if self.finished_at is None or self.duration_ms is None:
                raise ValueError("terminal run requires finish and duration")
            if self.status in {RunStatus.COMPLETED, RunStatus.PARTIAL_FAILED}:
                if self.report_id is None:
                    raise ValueError(
                        "completed or partial_failed run requires report_id"
                    )
            elif self.failure_code is None:
                raise ValueError("failed run requires failure_code")
        else:
            if (
                self.finished_at is not None
                or self.duration_ms is not None
                or self.report_id is not None
            ):
                raise ValueError("nonterminal run cannot contain final results")
            if self.failure_code is not None:
                raise ValueError("nonterminal run cannot contain failure_code")
            if self.status is RunStatus.QUEUED:
                if self.started_at is not None:
                    raise ValueError("queued run cannot contain started_at")
            elif self.started_at is None:
                raise ValueError("active run requires started_at")
        return self
