"""Schemas for read-only output and evidence validation."""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agents.risk_agent.schemas import RiskPolicyInput
from app.models.enums import RiskLevel


class SourceEvidence(BaseModel):
    """Evidence available to validate a candidate result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: str = Field(min_length=1)
    record_id: str = Field(min_length=1)
    org_id: str = Field(min_length=1)


class CandidateOutput(BaseModel):
    """Candidate agent output requiring validation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    record_ids: tuple[str, ...] = ()
    evidence_ids: tuple[str, ...] = ()
    risk_score: int | None = Field(default=None, ge=0, le=100)
    risk_level: RiskLevel | None = None

    @field_validator("record_ids", "evidence_ids")
    @classmethod
    def validate_identifiers(cls, values):
        if any(not value.strip() for value in values):
            raise ValueError("Identifiers cannot be blank.")
        if len(values) != len(set(values)):
            raise ValueError("Identifiers must be unique.")
        return values


class ReportTotals(BaseModel):
    """Optional expected and produced report totals."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    expected_total: Decimal
    actual_total: Decimal

    @field_validator("expected_total", "actual_total", mode="before")
    @classmethod
    def reject_float_totals(cls, value):
        if isinstance(value, (float, bool)):
            raise ValueError("Report totals must not use floats.")
        return value


class ValidationAgentInput(BaseModel):
    """Candidate output and its trusted source evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    candidate: CandidateOutput
    source_evidence: tuple[SourceEvidence, ...]
    risk_policy: RiskPolicyInput | None = None
    report_totals: ReportTotals | None = None


class ValidationIssue(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1)
    message: str = Field(min_length=1)


class ValidationAgentOutput(BaseModel):
    """Read-only validation result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    valid: bool
    issues: tuple[ValidationIssue, ...]
    verified_evidence_ids: tuple[str, ...]