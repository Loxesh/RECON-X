
"""Schemas for deterministic report preparation."""

from datetime import datetime, timezone
from enum import Enum
from math import isfinite
from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class ReportFormat(str, Enum):
    """Supported report formats."""

    PDF = "PDF"
    XLSX = "XLSX"


class ReportApprovalReference(BaseModel):
    """Approval metadata supplied by the trusted orchestrator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    approval_id: str = Field(min_length=1)
    approved_by: str = Field(min_length=1)
    approved_at: datetime
    workflow_run_id: str = Field(min_length=1)

    @field_validator("approval_id", "approved_by", "workflow_run_id")
    @classmethod
    def validate_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be blank.")
        return value

    @field_validator("approved_at")
    @classmethod
    def validate_approval_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Approval timestamp must include timezone information."
            )
        return value.astimezone(timezone.utc)


class ReportAgentInput(BaseModel):
    """Input supplied by the trusted workflow orchestrator."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    job_id: str = Field(min_length=1)
    report_format: ReportFormat
    approval: ReportApprovalReference
    verified_aggregates: dict[str, Any]
    audit_references: tuple[str, ...] = Field(min_length=1)
    include_narrative: bool = False

    @field_validator("job_id")
    @classmethod
    def validate_job_id(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Job ID cannot be blank.")
        return value

    @field_validator("audit_references", mode="before")
    @classmethod
    def normalize_audit_references(cls, value):
        if isinstance(value, list):
            return tuple(value)
        return value

    @field_validator("audit_references")
    @classmethod
    def validate_audit_references(cls, value):
        if any(not item.strip() for item in value):
            raise ValueError("Audit references cannot be blank.")
        if len(set(value)) != len(value):
            raise ValueError("Audit references must be unique.")
        return value

    @field_validator("verified_aggregates")
    @classmethod
    def validate_deterministic_values(cls, value):
        def inspect_value(item: Any, path: str) -> None:
            if isinstance(item, float):
                if not isfinite(item):
                    raise ValueError(
                        f"Non-finite numeric value at {path}."
                    )
                raise ValueError(
                    f"Floating-point value is not permitted at {path}; "
                    "use a decimal or integer representation."
                )

            if isinstance(item, dict):
                for key, nested in item.items():
                    if not isinstance(key, str):
                        raise ValueError(
                            "Report data keys must be strings."
                        )
                    inspect_value(nested, f"{path}.{key}")

            elif isinstance(item, (list, tuple)):
                for index, nested in enumerate(item):
                    inspect_value(nested, f"{path}[{index}]")

        inspect_value(value, "verified_aggregates")
        return value


class ReportDataset(BaseModel):
    """Deterministic report dataset."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
    )

    job_id: str = Field(min_length=1)
    report_format: ReportFormat
    figures_snapshot: dict[str, Any]
    audit_references: tuple[str, ...] = Field(min_length=1)
    approval_id: str = Field(min_length=1)
    approved_by: str = Field(min_length=1)
    approved_at: datetime
    workflow_run_id: str = Field(min_length=1)
    generated_at: datetime

    @field_validator("generated_at", "approved_at")
    @classmethod
    def validate_timestamps(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "Timestamp must include timezone information."
            )
        return value.astimezone(timezone.utc)


class ReportAgentOutput(BaseModel):
    """Validated Reporting Agent output."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        strict=True,
    )

    dataset: ReportDataset
