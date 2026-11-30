
"""Explicitly approved notification delivery adapter registry."""

import inspect
from typing import Protocol


class NotificationDeliveryError(Exception):
    """Base exception for notification delivery adapter failures."""


class DeliveryAdapterNotFound(NotificationDeliveryError):
    """Raised when no approved adapter exists for a channel."""


class NotificationDeliveryAdapter(Protocol):
    """Contract implemented by an explicitly approved delivery provider."""

    async def deliver(
        self,
        *,
        recipient_id: str,
        message_context: dict[str, str],
        idempotency_key: str,
    ) -> str | None:
        """Deliver a notification and return its provider reference."""
        ...


class NotificationAdapterRegistry:
    """Maps approved channels to explicitly registered adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, NotificationDeliveryAdapter] = {}

    def register(
        self,
        *,
        channel: str,
        adapter: NotificationDeliveryAdapter,
    ) -> None:
        """Register an adapter for one explicitly approved channel."""

        if not isinstance(channel, str) or not channel.strip():
            raise ValueError("Delivery channel cannot be blank.")

        if channel in self._adapters:
            raise ValueError("A delivery adapter is already registered.")

        deliver = getattr(adapter, "deliver", None)

        if deliver is None or not inspect.iscoroutinefunction(deliver):
            raise TypeError(
                "Delivery adapters must implement async deliver()."
            )

        self._adapters[channel] = adapter

    def get(
        self,
        channel: str,
    ) -> NotificationDeliveryAdapter:
        """Resolve only an explicitly registered delivery channel."""

        adapter = self._adapters.get(channel)

        if adapter is None:
            raise DeliveryAdapterNotFound(
                "No approved delivery adapter is registered."
            )

        return adapter

    def allowed_channels(self) -> frozenset[str]:
        """Return the immutable set of registered delivery channels."""

        return frozenset(self._adapters)
