
"""Outbox notification delivery processing."""

from __future__ import annotations

import logging
from typing import Any

from bson import ObjectId

from app.agents.communication_agent.delivery_adapters import (
    DeliveryAdapterNotFound,
    NotificationAdapterRegistry,
    NotificationDeliveryError,
)
from app.repositories.notification_outbox import (
    NotificationLeaseLost,
    NotificationOutboxRepository,
)

logger = logging.getLogger(__name__)


class NotificationDeliveryService:
    """Process one leased notification from the durable outbox."""

    def __init__(
        self,
        *,
        repository: NotificationOutboxRepository,
        adapters: NotificationAdapterRegistry,
        lease_seconds: int = 60,
    ) -> None:
        if (
            not isinstance(lease_seconds, int)
            or isinstance(lease_seconds, bool)
            or not 1 <= lease_seconds <= 3600
        ):
            raise ValueError(
                "lease_seconds must be between 1 and 3600."
            )

        self.repository = repository
        self.adapters = adapters
        self.lease_seconds = lease_seconds

    async def process_next(self) -> dict[str, Any] | None:
        """Claim and process one notification."""

        notification = self.repository.claim_next(
            lease_seconds=self.lease_seconds,
        )

        if notification is None:
            return None

        notification_id = notification.get("_id")
        lease_owner = notification.get("lease_owner")

        if not isinstance(notification_id, ObjectId):
            raise NotificationLeaseLost(
                "Claimed notification has an invalid identifier."
            )

        if not isinstance(lease_owner, str) or not lease_owner:
            raise NotificationLeaseLost(
                "Claimed notification has no valid lease owner."
            )

        channel = notification.get("channel")
        recipient_id = notification.get("recipient_id")
        message_context = notification.get("message_context")
        idempotency_key = notification.get("idempotency_key")

        try:
            if not all(
                isinstance(value, str) and value.strip()
                for value in (
                    channel,
                    recipient_id,
                    idempotency_key,
                )
            ):
                raise NotificationDeliveryError(
                    "Notification delivery data is invalid."
                )

            if not isinstance(message_context, dict):
                raise NotificationDeliveryError(
                    "Notification message context is invalid."
                )

            adapter = self.adapters.get(channel)

            provider_reference = await adapter.deliver(
                recipient_id=recipient_id,
                message_context=message_context,
                idempotency_key=idempotency_key,
            )

            self.repository.mark_sent(
                notification_id=notification_id,
                lease_owner=lease_owner,
                delivery_reference=provider_reference,
            )

            return {
                "notification_id": str(notification_id),
                "status": "SENT",
                "delivery_reference": provider_reference,
            }

        except NotificationLeaseLost:
            raise

        except DeliveryAdapterNotFound:
            status = self.repository.mark_failed(
                notification_id=notification_id,
                lease_owner=lease_owner,
                error_code="DELIVERY_ADAPTER_NOT_CONFIGURED",
            )

            logger.warning(
                "No delivery adapter configured for notification %s.",
                notification_id,
            )

            return {
                "notification_id": str(notification_id),
                "status": status,
                "error_code": "DELIVERY_ADAPTER_NOT_CONFIGURED",
            }

        except Exception:
            try:
                status = self.repository.mark_failed(
                    notification_id=notification_id,
                    lease_owner=lease_owner,
                    error_code="DELIVERY_FAILED",
                )
            except NotificationLeaseLost:
                logger.warning(
                    "Notification %s lost its lease while "
                    "recording delivery failure.",
                    notification_id,
                )
                raise

            logger.exception(
                "Notification delivery failed for %s.",
                notification_id,
            )

            return {
                "notification_id": str(notification_id),
                "status": status,
                "error_code": "DELIVERY_FAILED",
            }
