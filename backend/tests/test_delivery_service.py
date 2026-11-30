
from unittest.mock import MagicMock

import pytest
from bson import ObjectId

from app.agents.communication_agent.delivery_adapters import (
    DeliveryAdapterNotFound,
    NotificationAdapterRegistry,
)
from app.agents.communication_agent.delivery_service import (
    NotificationDeliveryService,
)
from app.repositories.notification_outbox import NotificationLeaseLost


class MockDeliveryAdapter:
    def __init__(self, reference="provider-reference-1"):
        self.reference = reference
        self.calls = []

    async def deliver(
        self,
        *,
        recipient_id,
        message_context,
        idempotency_key,
    ):
        self.calls.append({
            "recipient_id": recipient_id,
            "message_context": message_context,
            "idempotency_key": idempotency_key,
        })
        return self.reference


class FailingDeliveryAdapter:
    async def deliver(
        self,
        *,
        recipient_id,
        message_context,
        idempotency_key,
    ):
        raise RuntimeError("Simulated provider failure")


class LostLeaseRepository:
    def __init__(self, notification):
        self.notification = notification

    def claim_next(self, *, lease_seconds):
        return self.notification

    def mark_sent(self, **kwargs):
        raise NotificationLeaseLost("Lease lost")

    def mark_failed(self, **kwargs):
        raise NotificationLeaseLost("Lease lost")


@pytest.fixture
def repository():
    repo = MagicMock()

    notification = {
        "_id": ObjectId(),
        "org_id": "org-1",
        "idempotency_key": "notification-key-1",
        "channel": "email",
        "recipient_id": "user-1",
        "message_context": {
            "message": "Job completed."
        },
        "lease_owner": "worker-1",
        "status": "PROCESSING",
    }

    repo.claim_next.return_value = notification
    repo.mark_sent.return_value = True
    repo.mark_failed.return_value = "RETRY"

    return repo


@pytest.fixture
def adapters():
    return NotificationAdapterRegistry()


def make_service(repository, adapters):
    return NotificationDeliveryService(
        repository=repository,
        adapters=adapters,
        lease_seconds=60,
    )


@pytest.mark.asyncio
async def test_process_next_delivers_and_marks_sent(
    repository,
    adapters,
):
    adapter = MockDeliveryAdapter()

    adapters.register(
        channel="email",
        adapter=adapter,
    )

    service = make_service(repository, adapters)

    result = await service.process_next()

    assert result["status"] == "SENT"
    assert result["delivery_reference"] == "provider-reference-1"

    assert adapter.calls == [{
        "recipient_id": "user-1",
        "message_context": {
            "message": "Job completed."
        },
        "idempotency_key": "notification-key-1",
    }]

    repository.mark_sent.assert_called_once()

    kwargs = repository.mark_sent.call_args.kwargs
    assert kwargs["notification_id"] == repository.claim_next.return_value["_id"]
    assert kwargs["lease_owner"] == "worker-1"
    assert kwargs["delivery_reference"] == "provider-reference-1"


@pytest.mark.asyncio
async def test_process_next_returns_none_when_outbox_is_empty(
    repository,
    adapters,
):
    repository.claim_next.return_value = None

    service = make_service(repository, adapters)

    result = await service.process_next()

    assert result is None
    repository.mark_sent.assert_not_called()
    repository.mark_failed.assert_not_called()


@pytest.mark.asyncio
async def test_process_next_records_missing_adapter(
    repository,
    adapters,
):
    service = make_service(repository, adapters)

    result = await service.process_next()

    assert result["status"] == "RETRY"
    assert result["error_code"] == (
        "DELIVERY_ADAPTER_NOT_CONFIGURED"
    )

    repository.mark_failed.assert_called_once()

    assert (
        repository.mark_failed.call_args.kwargs["error_code"]
        == "DELIVERY_ADAPTER_NOT_CONFIGURED"
    )


@pytest.mark.asyncio
async def test_process_next_records_provider_failure(
    repository,
    adapters,
):
    adapters.register(
        channel="email",
        adapter=FailingDeliveryAdapter(),
    )

    service = make_service(repository, adapters)

    result = await service.process_next()

    assert result["status"] == "RETRY"
    assert result["error_code"] == "DELIVERY_FAILED"

    repository.mark_failed.assert_called_once_with(
        notification_id=repository.claim_next.return_value["_id"],
        lease_owner="worker-1",
        error_code="DELIVERY_FAILED",
    )

    repository.mark_sent.assert_not_called()


@pytest.mark.asyncio
async def test_process_next_propagates_lost_lease(
    repository,
    adapters,
):
    adapters.register(
        channel="email",
        adapter=MockDeliveryAdapter(),
    )

    repository.mark_sent.side_effect = NotificationLeaseLost(
        "Lease lost"
    )

    service = make_service(repository, adapters)

    with pytest.raises(NotificationLeaseLost):
        await service.process_next()

    repository.mark_failed.assert_not_called()


@pytest.mark.asyncio
async def test_process_next_propagates_lost_lease_while_recording_failure(
    repository,
    adapters,
):
    adapters.register(
        channel="email",
        adapter=FailingDeliveryAdapter(),
    )

    repository.mark_failed.side_effect = NotificationLeaseLost(
        "Lease lost"
    )

    service = make_service(repository, adapters)

    with pytest.raises(NotificationLeaseLost):
        await service.process_next()


@pytest.mark.parametrize(
    "field,value",
    [
        ("channel", ""),
        ("recipient_id", ""),
        ("idempotency_key", ""),
        ("message_context", None),
        ("message_context", "invalid"),
    ],
)
@pytest.mark.asyncio
async def test_process_next_rejects_invalid_notification_data(
    repository,
    adapters,
    field,
    value,
):
    notification = dict(repository.claim_next.return_value)
    notification[field] = value
    repository.claim_next.return_value = notification

    service = make_service(repository, adapters)

    result = await service.process_next()

    assert result["status"] == "RETRY"
    assert result["error_code"] == "DELIVERY_FAILED"
    repository.mark_failed.assert_called_once()


@pytest.mark.asyncio
async def test_process_next_rejects_invalid_notification_id(
    repository,
    adapters,
):
    notification = dict(repository.claim_next.return_value)
    notification["_id"] = "invalid-id"
    repository.claim_next.return_value = notification

    service = make_service(repository, adapters)

    with pytest.raises(NotificationLeaseLost):
        await service.process_next()


@pytest.mark.asyncio
async def test_process_next_rejects_missing_lease_owner(
    repository,
    adapters,
):
    notification = dict(repository.claim_next.return_value)
    notification["lease_owner"] = None
    repository.claim_next.return_value = notification

    service = make_service(repository, adapters)

    with pytest.raises(NotificationLeaseLost):
        await service.process_next()


@pytest.mark.parametrize("lease_seconds", [0, 3601, True, "60"])
def test_delivery_service_rejects_invalid_lease_duration(
    repository,
    adapters,
    lease_seconds,
):
    with pytest.raises(ValueError):
        NotificationDeliveryService(
            repository=repository,
            adapters=adapters,
            lease_seconds=lease_seconds,
        )


@pytest.mark.asyncio
async def test_delivery_service_uses_configured_lease_duration(
    repository,
    adapters,
):
    service = NotificationDeliveryService(
        repository=repository,
        adapters=adapters,
        lease_seconds=120,
    )

    repository.claim_next.return_value = None

    await service.process_next()

    repository.claim_next.assert_called_once_with(
        lease_seconds=120
    )
