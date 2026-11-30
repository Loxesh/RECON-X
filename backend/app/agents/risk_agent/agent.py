"""Deterministic, policy-based risk assessment agent."""

from app.agents.base_agent import AgentContext, BaseAgent
from app.agents.tool_registry import ToolRegistry
from app.agents.risk_agent.schemas import (
    RiskAgentInput,
    RiskAgentOutput,
    RiskAssessment,
)
from app.models.enums import RiskLevel


class RiskAgent(BaseAgent[RiskAgentInput, RiskAgentOutput]):
    """Classifies an upstream risk score using organisation thresholds.

    This agent does not calculate the underlying score, modify transactions,
    approve financial actions, or make LLM-based risk decisions.
    """

    agent_name = "risk_agent"
    input_model = RiskAgentInput
    output_model = RiskAgentOutput

    def __init__(
        self,
        *,
        tool_registry: ToolRegistry,
        timeout_seconds: float = 30.0,
    ) -> None:
        super().__init__(
            tool_registry=tool_registry,
            timeout_seconds=timeout_seconds,
        )

    async def execute(
        self,
        input_data: RiskAgentInput,
        context: AgentContext,
    ) -> RiskAgentOutput:
        score = input_data.risk_score
        policy = input_data.policy

        if score >= policy.high_risk_threshold:
            level = RiskLevel.HIGH
            flags = ("HIGH_RISK", "MANUAL_REVIEW_REQUIRED")
            reasons = (
                "Risk score meets or exceeds the organisation's high-risk threshold.",
            )
        elif score >= policy.medium_risk_threshold:
            level = RiskLevel.MEDIUM
            flags = ("MEDIUM_RISK", "REVIEW_RECOMMENDED")
            reasons = (
                "Risk score meets or exceeds the organisation's medium-risk threshold.",
            )
        else:
            level = RiskLevel.LOW
            flags = ()
            reasons = (
                "Risk score is below the organisation's medium-risk threshold.",
            )

        rationale = None
        if input_data.include_rationale:
            rationale = (
                f"Risk score {score}/100 classified as {level.value} "
                f"using organisation thresholds: medium="
                f"{policy.medium_risk_threshold}, high="
                f"{policy.high_risk_threshold}."
            )

        return RiskAgentOutput(
            assessment=RiskAssessment(
                risk_score=score,
                risk_level=level,
                risk_flags=flags,
                reasons=reasons,
                evidence_ids=input_data.evidence_ids,
                rationale=rationale,
            )
        )