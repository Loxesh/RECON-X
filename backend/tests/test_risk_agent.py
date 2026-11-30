import pytest
from pydantic import ValidationError

from app.agents.base_agent import AgentContext, AgentStatus
from app.agents.risk_agent.agent import RiskAgent
from app.agents.risk_agent.schemas import RiskAgentOutput
from app.agents.tool_registry import ToolRegistry
from app.models.enums import RiskLevel


@pytest.fixture
def context():
    return AgentContext(
        org_id="org-1",
        job_id="job-1",
        workflow_run_id="run-1",
        correlation_id="corr-1",
    )


@pytest.fixture
def agent():
    return RiskAgent(tool_registry=ToolRegistry())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (20, RiskLevel.LOW),
        (40, RiskLevel.MEDIUM),
        (69, RiskLevel.MEDIUM),
        (70, RiskLevel.HIGH),
        (100, RiskLevel.HIGH),
    ],
)
async def test_risk_agent_applies_policy_thresholds(
    agent,
    context,
    score,
    expected,
):
    result = await agent.run(
        payload={
            "risk_score": score,
            "policy": {
                "medium_risk_threshold": 40,
                "high_risk_threshold": 70,
            },
            "evidence_ids": ["evidence-1"],
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.assessment.risk_level == expected
    assert result.output.assessment.evidence_ids == ("evidence-1",)


@pytest.mark.asyncio
async def test_risk_agent_can_omit_rationale(agent, context):
    result = await agent.run(
        payload={
            "risk_score": 20,
            "policy": {
                "medium_risk_threshold": 40,
                "high_risk_threshold": 70,
            },
            "evidence_ids": ["evidence-1"],
            "include_rationale": False,
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.assessment.rationale is None


@pytest.mark.asyncio
async def test_invalid_policy_threshold_order_is_rejected(agent, context):
    result = await agent.run(
        payload={
            "risk_score": 50,
            "policy": {
                "medium_risk_threshold": 70,
                "high_risk_threshold": 40,
            },
            "evidence_ids": ["evidence-1"],
        },
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT
    assert result.output is None


@pytest.mark.asyncio
async def test_score_outside_range_is_rejected(agent, context):
    result = await agent.run(
        payload={
            "risk_score": 101,
            "policy": {
                "medium_risk_threshold": 40,
                "high_risk_threshold": 70,
            },
            "evidence_ids": ["evidence-1"],
        },
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT


def test_risk_output_rejects_unapproved_fields():
    with pytest.raises(ValidationError):
        RiskAgentOutput.model_validate(
            {
                "assessment": {
                    "risk_score": 80,
                    "risk_level": "HIGH",
                    "risk_flags": ["HIGH_RISK"],
                    "reasons": ["Policy threshold reached."],
                    "evidence_ids": ["evidence-1"],
                    "rationale": "High risk.",
                    "approved": True,
                }
            }
        )