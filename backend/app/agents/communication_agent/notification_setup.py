
"""Registration of the tenant-scoped notification outbox capability."""

from typing import Any

from app.agents.communication_agent.schemas import (
    DeliveryStatus,
    DeliveryToolInput,
    DeliveryToolOutput,
)
from app.agents.tool_registry import ToolRegistry
from app.repositories.notification_outbox import (
    NotificationOutboxRepository,
)


TOOL_NAME = "notification.enqueue"
AGENT_NAME = "communication_agent"


def register_notification_tools(
    *,
    database: Any,
    registry: ToolRegistry,
) -> None:
    """Register and grant the notification enqueue capability."""

    collection = database["notification_outbox"]

    # Ensure the unique idempotency constraint exists before accepting work.
    collection.create_index(
        [("org_id", 1), ("idempotency_key", 1)],
        unique=True,
        name="uq_notification_org_idempotency",
    )
    collection.create_index(
        [
            ("org_id", 1),
            ("status", 1),
            ("next_attempt_at", 1),
            ("created_at", 1),
        ],
        name="ix_notification_outbox_pending",
    )
    collection.create_index(
        [
            ("org_id", 1),
            ("status", 1),
            ("lease_until", 1),
        ],
        name="ix_notification_outbox_lease",
    )

    async def enqueue_notification(
        payload: DeliveryToolInput,
    ) -> DeliveryToolOutput:
        """Persist a notification without claiming external delivery."""

        repository = NotificationOutboxRepository(
            collection=collection,
            org_id=payload.org_id,
        )

        document, _created = repository.enqueue(
            idempotency_key=payload.idempotency_key,
            event_id=payload.event_id,
            event_type=payload.event_type,
            job_id=payload.job_id,
            workflow_run_id=payload.workflow_run_id,
            recipient_id=payload.recipient_id,
            channel=payload.channel,
            message_context=payload.message_context,
        )

        # An idempotency-key collision must not silently reuse a record
        # belonging to a different event or delivery request.
        expected_values = {
            "event_id": payload.event_id,
            "event_type": payload.event_type,
            "job_id": payload.job_id,
            "workflow_run_id": payload.workflow_run_id,
            "recipient_id": payload.recipient_id,
            "channel": payload.channel,
            "message_context": payload.message_context,
        }

        for field, expected in expected_values.items():
            if document.get(field) != expected:
                raise ValueError(
                    "Notification idempotency key was reused "
                    "with different request data."
                )

        stored_status = document.get("status")

        if stored_status == "SENT":
            status = DeliveryStatus.SENT
        elif stored_status == "FAILED":
            status = DeliveryStatus.FAILED
        elif stored_status in {"PENDING", "RETRY", "PROCESSING"}:
            status = DeliveryStatus.PENDING
        else:
            raise ValueError("Notification has an unsupported status.")

        return DeliveryToolOutput(
            status=status,
            delivery_reference=document.get("delivery_reference"),
            error_code=document.get("error_code"),
        )

    registry.register_tool(
        name=TOOL_NAME,
        input_model=DeliveryToolInput,
        output_model=DeliveryToolOutput,
        handler=enqueue_notification,
        timeout_seconds=10.0,
    )

    registry.grant_tool(
        agent_name=AGENT_NAME,
        tool_name=TOOL_NAME,
    )
