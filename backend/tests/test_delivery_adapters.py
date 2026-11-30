
import pytest

from app.agents.communication_agent.delivery_adapters import (
    DeliveryAdapterNotFound,
    NotificationAdapterRegistry,
)


class MockDeliveryAdapter:
    async def deliver(
        self,
        *,
        recipient_id: str,
        message_context: dict[str, str],
        idempotency_key: str,
    ) -> str | None:
        return "provider-reference-1"


class InvalidSyncAdapter:
    def deliver(
        self,
        *,
        recipient_id: str,
        message_context: dict[str, str],
        idempotency_key: str,
    ) -> str | None:
        return "provider-reference-1"


class MissingDeliverAdapter:
    pass


def test_register_and_retrieve_approved_adapter():
    registry = NotificationAdapterRegistry()
    adapter = MockDeliveryAdapter()

    registry.register(
        channel="email",
        adapter=adapter,
    )

    assert registry.get("email") is adapter


def test_unregistered_channel_is_rejected():
    registry = NotificationAdapterRegistry()

    with pytest.raises(DeliveryAdapterNotFound):
        registry.get("email")


def test_duplicate_channel_registration_is_rejected():
    registry = NotificationAdapterRegistry()

    registry.register(
        channel="email",
        adapter=MockDeliveryAdapter(),
    )

    with pytest.raises(ValueError):
        registry.register(
            channel="email",
            adapter=MockDeliveryAdapter(),
        )


@pytest.mark.parametrize("channel", ["", " ", "\t", "\n"])
def test_blank_channel_is_rejected(channel):
    registry = NotificationAdapterRegistry()

    with pytest.raises(ValueError):
        registry.register(
            channel=channel,
            adapter=MockDeliveryAdapter(),
        )


def test_non_string_channel_is_rejected():
    registry = NotificationAdapterRegistry()

    with pytest.raises(ValueError):
        registry.register(
            channel=None,
            adapter=MockDeliveryAdapter(),
        )


def test_synchronous_adapter_is_rejected():
    registry = NotificationAdapterRegistry()

    with pytest.raises(TypeError):
        registry.register(
            channel="email",
            adapter=InvalidSyncAdapter(),
        )


def test_adapter_without_deliver_method_is_rejected():
    registry = NotificationAdapterRegistry()

    with pytest.raises(TypeError):
        registry.register(
            channel="email",
            adapter=MissingDeliverAdapter(),
        )


def test_allowed_channels_returns_registered_channels():
    registry = NotificationAdapterRegistry()

    registry.register(
        channel="email",
        adapter=MockDeliveryAdapter(),
    )
    registry.register(
        channel="sms",
        adapter=MockDeliveryAdapter(),
    )

    assert registry.allowed_channels() == frozenset(
        {"email", "sms"}
    )


def test_allowed_channels_is_immutable():
    registry = NotificationAdapterRegistry()

    registry.register(
        channel="email",
        adapter=MockDeliveryAdapter(),
    )

    channels = registry.allowed_channels()

    assert isinstance(channels, frozenset)

    with pytest.raises(AttributeError):
        channels.add("sms")


@pytest.mark.asyncio
async def test_registered_adapter_delivers_notification():
    registry = NotificationAdapterRegistry()
    adapter = MockDeliveryAdapter()

    registry.register(
        channel="email",
        adapter=adapter,
    )

    result = await registry.get("email").deliver(
        recipient_id="user-1",
        message_context={"message": "Job completed."},
        idempotency_key="notification-key-1",
    )

    assert result == "provider-reference-1"
