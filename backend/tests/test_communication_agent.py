
import pytest

from app.agents.base_agent import AgentContext, AgentStatus
from app.agents.communication_agent.agent import CommunicationAgent
from app.agents.communication_agent.schemas import (
    DeliveryStatus,
    DeliveryToolInput,
    DeliveryToolOutput,
)
from app.agents.tool_registry import ToolRegistry


NOTIFICATION_TOOL = "notification.enqueue"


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
    return CommunicationAgent(tool_registry=registry)


def valid_payload():
    return {
        "event": {
            "event_id": "event-1",
            "event_type": "JOB_COMPLETED",
            "job_id": "job-1",
            "workflow_run_id": "run-1",
        },
        "recipient_id": "user-1",
        "channel": "email",
        "recipient_policy": {
            "allowed_recipient_ids": ["user-1"],
            "allowed_channels": ["email"],
        },
        "message_context": {
            "message": "Job completed."
        },
        "idempotency_key": "notification-key-1",
    }


@pytest.mark.asyncio
async def test_communication_agent_enqueues_notification_through_registered_tool(
    registry,
    agent,
    context,
):
    calls = []

    async def handler(payload: DeliveryToolInput):
        calls.append(payload)

        return DeliveryToolOutput(
            status=DeliveryStatus.PENDING,
        )

    registry.register_tool(
        name=NOTIFICATION_TOOL,
        input_model=DeliveryToolInput,
        output_model=DeliveryToolOutput,
        handler=handler,
    )

    registry.grant_tool(
        agent_name=agent.agent_name,
        tool_name=NOTIFICATION_TOOL,
    )

    result = await agent.run(
        payload=valid_payload(),
        context=context,
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output.status == DeliveryStatus.PENDING

    assert len(calls) == 1
    assert calls[0].org_id == context.org_id
    assert calls[0].idempotency_key == "notification-key-1"
    assert calls[0].event_id == "event-1"
    assert calls[0].job_id == context.job_id
    assert calls[0].workflow_run_id == context.workflow_run_id


@pytest.mark.asyncio
async def test_communication_agent_rejects_unauthorized_recipient(
    agent,
    context,
):
    payload = valid_payload()
    payload["recipient_id"] = "user-2"

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT
    assert result.output is None


@pytest.mark.asyncio
async def test_communication_agent_rejects_unauthorized_channel(
    agent,
    context,
):
    payload = valid_payload()
    payload["channel"] = "unapproved-channel"

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.INVALID_INPUT
    assert result.output is None


@pytest.mark.asyncio
async def test_communication_agent_rejects_workflow_mismatch(
    agent,
    context,
):
    payload = valid_payload()
    payload["event"]["workflow_run_id"] = "another-run"

    result = await agent.run(
        payload=payload,
        context=context,
    )

    assert result.status == AgentStatus.FAILED
    assert result.output is None


@pytest.mark.asyncio
async def test_communication_agent_cannot_use_ungranted_tool(
    registry,
    agent,
    context,
):
    async def handler(payload: DeliveryToolInput):
        return DeliveryToolOutput(
            status=DeliveryStatus.PENDING,
        )

    registry.register_tool(
        name=NOTIFICATION_TOOL,
        input_model=DeliveryToolInput,
        output_model=DeliveryToolOutput,
        handler=handler,
    )

    result = await agent.run(
        payload=valid_payload(),
        context=context,
    )

    assert result.status == AgentStatus.FAILED
    assert result.output is None

    assert (
        registry.allowed_tools(agent.agent_name)
        == frozenset()
    )
