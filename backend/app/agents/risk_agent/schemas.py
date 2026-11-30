"""Schemas for deterministic risk assessment."""

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import RiskLevel


class RiskPolicyInput(BaseModel):
    """Organisation risk thresholds supplied by trusted application context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    high_risk_threshold: int = Field(ge=0, le=100)
    medium_risk_threshold: int = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_threshold_order(self):
        if self.high_risk_threshold <= self.medium_risk_threshold:
            raise ValueError(
                "High-risk threshold must exceed medium-risk threshold."
            )
        return self


class RiskAgentInput(BaseModel):
    """Risk features produced by upstream deterministic processing."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    risk_score: int = Field(ge=0, le=100)
    policy: RiskPolicyInput
    evidence_ids: tuple[str, ...] = Field(min_length=1)
    include_rationale: bool = True

    @model_validator(mode="after")
    def validate_evidence_ids(self):
        if any(not item.strip() for item in self.evidence_ids):
            raise ValueError("Evidence IDs cannot be blank.")

        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Evidence IDs must be unique.")

        return self


class RiskAssessment(BaseModel):
    """Policy-derived risk classification."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    risk_score: int = Field(ge=0, le=100)
    risk_level: RiskLevel
    risk_flags: tuple[str, ...]
    reasons: tuple[str, ...]
    evidence_ids: tuple[str, ...]
    rationale: str | None = None


class RiskAgentOutput(BaseModel):
    """Validated Risk Agent response."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    assessment: RiskAssessment