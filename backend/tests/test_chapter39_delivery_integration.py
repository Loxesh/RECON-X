
from datetime import datetime, timezone
from typing import Any

import pytest
from bson import ObjectId

from app.agents.base_agent import AgentContext, AgentStatus
from app.agents.communication_agent.delivery_adapters import (
    DeliveryAdapterNotFound,
    NotificationAdapterRegistry,
)
from app.agents.communication_agent.delivery_service import (
    NotificationDeliveryService,
)
from app.agents.reporting_agent.agent import ReportingAgent
from app.agents.tool_registry import ToolRegistry


ORG_ID = "org-1"


class FakeOutboxRepository:
    """Small repository double for delivery-service integration tests."""

    def __init__(self, notification: dict[str, Any]) -> None:
        self.notification = notification
        self.sent: list[dict[str, Any]] = []
        self.failed: list[dict[str, Any]] = []

    def claim_next(self, *, lease_seconds: int) -> dict[str, Any]:
        return self.notification

    def mark_sent(self, **kwargs: Any) -> bool:
        self.sent.append(kwargs)
        return True

    def mark_failed(self, **kwargs: Any) -> str:
        self.failed.append(kwargs)
        return "RETRY"


class SuccessfulAdapter:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def deliver(
        self,
        *,
        recipient_id: str,
        message_context: dict[str, str],
        idempotency_key: str,
    ) -> str:
        self.calls.append(
            {
                "recipient_id": recipient_id,
                "message_context": message_context,
                "idempotency_key": idempotency_key,
            }
        )
        return "provider-reference-123"


class FailingAdapter:
    async def deliver(
        self,
        *,
        recipient_id: str,
        message_context: dict[str, str],
        idempotency_key: str,
    ) -> str:
        raise RuntimeError("Provider unavailable")


def claimed_notification() -> dict[str, Any]:
    return {
        "_id": ObjectId(),
        "org_id": ORG_ID,
        "status": "PROCESSING",
        "lease_owner": "worker-1",
        "channel": "email",
        "recipient_id": "user-1",
        "message_context": {"message": "Job completed."},
        "idempotency_key": "notification-key-1",
    }


def make_delivery_service(
    repository: FakeOutboxRepository,
    adapters: NotificationAdapterRegistry,
) -> NotificationDeliveryService:
    return NotificationDeliveryService(
        repository=repository,
        adapters=adapters,
        lease_seconds=60,
    )


@pytest.mark.asyncio
async def test_reporting_agent_preserves_verified_report_figures():
    context = AgentContext(
        org_id=ORG_ID,
        job_id="job-1",
        workflow_run_id="run-1",
        correlation_id="corr-1",
    )
    agent = ReportingAgent(tool_registry=ToolRegistry())

    verified_aggregates = {
        "transaction_count": 12,
        "matched_count": 9,
        "exception_count": 3,
        "totals": {
            "bank": "1500.00",
            "ledger": "1450.00",
        },
    }

    payload = {
        "job_id": "job-1",
        "report_format": "PDF",
        "approval": {
            "approval_id": "approval-1",
            "approved_by": "reviewer-1",
            "approved_at": datetime.now(timezone.utc),
            "workflow_run_id": "run-1",
        },
        "verified_aggregates": verified_aggregates,
        "audit_references": ["audit-1", "audit-2"],
        "include_narrative": False,
    }

    result = await agent.run(payload=payload, context=context)

    assert result.status == AgentStatus.SUCCESS
    assert result.output is not None
    assert result.output.dataset.figures_snapshot == verified_aggregates
    assert result.output.dataset.audit_references == (
        "audit-1",
        "audit-2",
    )
    assert result.output.dataset.approval_id == "approval-1"


@pytest.mark.asyncio
async def test_delivery_service_sends_using_registered_adapter():
    notification = claimed_notification()
    repository = FakeOutboxRepository(notification)
    adapters = NotificationAdapterRegistry()
    adapter = SuccessfulAdapter()

    adapters.register(channel="email", adapter=adapter)

    service = make_delivery_service(repository, adapters)
    result = await service.process_next()

    assert result is not None
    assert result["status"] == "SENT"
    assert result["delivery_reference"] == "provider-reference-123"

    assert len(adapter.calls) == 1
    assert adapter.calls[0]["idempotency_key"] == "notification-key-1"
    assert adapter.calls[0]["recipient_id"] == "user-1"

    assert len(repository.sent) == 1
    assert repository.sent[0]["notification_id"] == notification["_id"]
    assert repository.sent[0]["lease_owner"] == "worker-1"
    assert not repository.failed


@pytest.mark.asyncio
async def test_delivery_service_records_provider_failure_for_retry():
    notification = claimed_notification()
    repository = FakeOutboxRepository(notification)
    adapters = NotificationAdapterRegistry()

    adapters.register(channel="email", adapter=FailingAdapter())

    service = make_delivery_service(repository, adapters)
    result = await service.process_next()

    assert result is not None
    assert result["status"] == "RETRY"
    assert result["error_code"] == "DELIVERY_FAILED"

    assert not repository.sent
    assert len(repository.failed) == 1
    assert repository.failed[0]["notification_id"] == notification["_id"]
    assert repository.failed[0]["lease_owner"] == "worker-1"
    assert repository.failed[0]["error_code"] == "DELIVERY_FAILED"


@pytest.mark.asyncio
async def test_delivery_service_records_unconfigured_channel():
    notification = claimed_notification()
    repository = FakeOutboxRepository(notification)
    adapters = NotificationAdapterRegistry()

    service = make_delivery_service(repository, adapters)
    result = await service.process_next()

    assert result is not None
    assert result["status"] == "RETRY"
    assert result["error_code"] == "DELIVERY_ADAPTER_NOT_CONFIGURED"

    assert not repository.sent
    assert len(repository.failed) == 1
    assert (
        repository.failed[0]["error_code"]
        == "DELIVERY_ADAPTER_NOT_CONFIGURED"
    )


@pytest.mark.asyncio
async def test_delivery_service_returns_none_when_outbox_is_empty():
    repository = FakeOutboxRepository(notification={})
    repository.claim_next = lambda *, lease_seconds: None

    service = make_delivery_service(
        repository,
        NotificationAdapterRegistry(),
    )

    assert await service.process_next() is None
    assert not repository.sent
    assert not repository.failed
