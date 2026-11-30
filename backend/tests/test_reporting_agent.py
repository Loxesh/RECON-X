
from datetime import datetime, timezone

import pytest

from app.agents.base_agent import AgentContext, AgentStatus
from app.agents.reporting_agent.agent import ReportingAgent
from app.agents.tool_registry import ToolRegistry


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
    return ReportingAgent(tool_registry=registry)


def valid_payload():
    return {
        "job_id": "job-1",
        "report_format": "PDF",
        "approval": {
            "approval_id": "approval-1",
            "approved_by": "reviewer-1",
            "approved_at": datetime.now(timezone.utc),
            "workflow_run_id": "run-1",
        },
        "verified_aggregates": {
            "transaction_count": 10,
            "total_amount": "1500.00",
        },
        "audit_references": ["audit-1"],
        "include_narrative": False,
    }


@pytest.mark.asyncio
async def test_reporting_agent_prepares_report_dataset(agent, context):
    result = await agent.run(
        payload=valid_payload(),
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.dataset.job_id == "job-1"
    assert (
        result.output.dataset.figures_snapshot["total_amount"]
        == "1500.00"
    )
    assert result.output.dataset.approval_id == "approval-1"
    assert result.output.dataset.audit_references == ("audit-1",)


@pytest.mark.asyncio
async def test_reporting_agent_rejects_job_context_mismatch(agent, context):
    payload = valid_payload()
    payload["job_id"] = "another-job"

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.FAILED
    assert result.output is None


@pytest.mark.asyncio
async def test_reporting_agent_rejects_workflow_mismatch(agent, context):
    payload = valid_payload()
    payload["approval"]["workflow_run_id"] = "another-run"

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.FAILED
    assert result.output is None


@pytest.mark.asyncio
async def test_reporting_agent_rejects_floating_point_figures(agent, context):
    payload = valid_payload()
    payload["verified_aggregates"]["total_amount"] = 1500.50

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT
    assert result.output is None


@pytest.mark.asyncio
async def test_reporting_agent_rejects_missing_audit_references(
    agent,
    context,
):
    payload = valid_payload()
    payload["audit_references"] = []

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT
    assert result.output is None


def test_reporting_agent_has_no_mutation_tools(registry, agent):
    assert registry.allowed_tools(agent.agent_name) == frozenset()
