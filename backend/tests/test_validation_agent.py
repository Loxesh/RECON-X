import pytest

from app.agents.base_agent import AgentContext, AgentStatus
from app.agents.tool_registry import ToolRegistry
from app.agents.validation_agent.agent import ValidationAgent


@pytest.fixture
def context():
    return AgentContext(
        org_id="org-1",
        job_id="job-1",
        workflow_run_id="run-1",
        correlation_id="corr-1",
    )


@pytest.fixture
def registry():
    return ToolRegistry()


@pytest.fixture
def agent(registry):
    return ValidationAgent(tool_registry=registry)


@pytest.mark.asyncio
async def test_validation_agent_accepts_supported_output(agent, context):
    result = await agent.run(
        payload={
            "candidate": {
                "record_ids": ["txn-1"],
                "evidence_ids": ["evidence-1"],
                "risk_score": 80,
                "risk_level": "HIGH",
            },
            "source_evidence": [
                {
                    "evidence_id": "evidence-1",
                    "record_id": "txn-1",
                    "org_id": "org-1",
                }
            ],
            "risk_policy": {
                "medium_risk_threshold": 40,
                "high_risk_threshold": 70,
            },
            "report_totals": {
                "expected_total": "100.00",
                "actual_total": "100.00",
            },
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.valid is True
    assert result.output.verified_evidence_ids == ("evidence-1",)


@pytest.mark.asyncio
async def test_validation_rejects_missing_evidence(agent, context):
    result = await agent.run(
        payload={
            "candidate": {
                "record_ids": ["txn-1"],
                "evidence_ids": ["missing-evidence"],
            },
            "source_evidence": [],
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.valid is False
    assert any(
        issue.code == "EVIDENCE_NOT_FOUND"
        for issue in result.output.issues
    )


@pytest.mark.asyncio
async def test_validation_rejects_cross_tenant_evidence(agent, context):
    result = await agent.run(
        payload={
            "candidate": {
                "record_ids": ["txn-1"],
                "evidence_ids": ["evidence-1"],
            },
            "source_evidence": [
                {
                    "evidence_id": "evidence-1",
                    "record_id": "txn-1",
                    "org_id": "another-org",
                }
            ],
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.valid is False
    assert any(
        issue.code == "TENANT_MISMATCH"
        for issue in result.output.issues
    )
    assert result.output.verified_evidence_ids == ()


@pytest.mark.asyncio
async def test_validation_rejects_incorrect_risk_classification(agent, context):
    result = await agent.run(
        payload={
            "candidate": {
                "risk_score": 85,
                "risk_level": "MEDIUM",
            },
            "source_evidence": [],
            "risk_policy": {
                "medium_risk_threshold": 40,
                "high_risk_threshold": 70,
            },
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.valid is False
    assert any(
        issue.code == "RISK_POLICY_MISMATCH"
        for issue in result.output.issues
    )


@pytest.mark.asyncio
async def test_validation_rejects_inconsistent_report_totals(agent, context):
    result = await agent.run(
        payload={
            "candidate": {},
            "source_evidence": [],
            "report_totals": {
                "expected_total": "100.00",
                "actual_total": "95.00",
            },
        },
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.valid is False
    assert any(
        issue.code == "REPORT_TOTAL_MISMATCH"
        for issue in result.output.issues
    )


def test_validation_agent_has_no_mutation_tools(registry, agent):
    assert registry.allowed_tools(agent.agent_name) == frozenset()