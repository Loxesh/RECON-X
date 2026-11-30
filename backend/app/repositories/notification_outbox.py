
"""Tenant-scoped, idempotent MongoDB notification outbox."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

from bson import ObjectId
from pymongo import ASCENDING, ReturnDocument
from pymongo.collection import Collection
from pymongo.errors import DuplicateKeyError

from app.models.bson import to_bson_value


class NotificationOutboxError(Exception):
    """Base exception for notification outbox operations."""


class NotificationNotFound(NotificationOutboxError):
    """Raised when a tenant-scoped notification cannot be found."""


class NotificationLeaseLost(NotificationOutboxError):
    """Raised when a worker no longer owns a notification lease."""


class NotificationOutboxRepository:
    """Persist and coordinate notification delivery per organisation.

    All database queries are scoped to the trusted organisation ID.
    """

    def __init__(self, collection: Collection, org_id: str) -> None:
        if not isinstance(org_id, str) or not org_id.strip():
            raise ValueError("A valid organisation ID is required.")

        self.collection = collection
        self.org_id = org_id.strip()

    def ensure_indexes(self) -> None:
        """Create indexes required for idempotency and worker claiming."""

        self.collection.create_index(
            [("org_id", ASCENDING), ("idempotency_key", ASCENDING)],
            unique=True,
            name="uq_notification_org_idempotency",
        )

        self.collection.create_index(
            [
                ("org_id", ASCENDING),
                ("status", ASCENDING),
                ("next_attempt_at", ASCENDING),
                ("created_at", ASCENDING),
            ],
            name="ix_notification_outbox_pending",
        )

        self.collection.create_index(
            [
                ("org_id", ASCENDING),
                ("status", ASCENDING),
                ("lease_until", ASCENDING),
            ],
            name="ix_notification_outbox_lease",
        )

    def enqueue(
        self,
        *,
        idempotency_key: str,
        event_id: str,
        event_type: str,
        job_id: str,
        workflow_run_id: str,
        recipient_id: str,
        channel: str,
        message_context: dict[str, str],
        max_attempts: int = 5,
    ) -> tuple[dict[str, Any], bool]:
        """Create a notification once using its idempotency key.

        Returns:
            Tuple of (notification document, created flag).
        """

        required_values = {
            "idempotency_key": idempotency_key,
            "event_id": event_id,
            "event_type": event_type,
            "job_id": job_id,
            "workflow_run_id": workflow_run_id,
            "recipient_id": recipient_id,
            "channel": channel,
        }

        for field, value in required_values.items():
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field} must be a non-empty string."
                )

        if (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or not 1 <= max_attempts <= 20
        ):
            raise ValueError(
                "max_attempts must be between 1 and 20."
            )

        if not isinstance(message_context, dict) or not message_context:
            raise ValueError("message_context cannot be empty.")

        for key, value in message_context.items():
            if (
                not isinstance(key, str)
                or not key.strip()
                or not isinstance(value, str)
            ):
                raise ValueError("Invalid message_context entry.")

        now = datetime.now(timezone.utc)

        document = to_bson_value({
            "org_id": self.org_id,
            "idempotency_key": idempotency_key,
            "event_id": event_id,
            "event_type": event_type,
            "job_id": job_id,
            "workflow_run_id": workflow_run_id,
            "recipient_id": recipient_id,
            "channel": channel,
            "message_context": message_context,
            "status": "PENDING",
            "attempt_count": 0,
            "max_attempts": max_attempts,
            "next_attempt_at": now,
            "lease_owner": None,
            "lease_until": None,
            "delivery_reference": None,
            "error_code": None,
            "last_attempt_at": None,
            "created_at": now,
            "updated_at": now,
            "schema_version": 1,
        })

        try:
            result = self.collection.insert_one(document)
            document["_id"] = result.inserted_id
            return document, True

        except DuplicateKeyError:
            existing = self.collection.find_one({
                "org_id": self.org_id,
                "idempotency_key": idempotency_key,
            })

            if existing is None:
                raise

            return existing, False

    def get_by_id(
        self,
        notification_id: str,
    ) -> dict[str, Any] | None:
        """Retrieve a notification within the current organisation."""

        if not ObjectId.is_valid(notification_id):
            return None

        return self.collection.find_one({
            "org_id": self.org_id,
            "_id": ObjectId(notification_id),
        })

    def claim_next(
        self,
        *,
        lease_seconds: int = 60,
    ) -> dict[str, Any] | None:
        """Atomically claim one eligible notification.

        Expired PROCESSING leases are reclaimed. Notifications that have
        exhausted their individual attempt limit are marked FAILED first.
        """

        if (
            not isinstance(lease_seconds, int)
            or isinstance(lease_seconds, bool)
            or not 1 <= lease_seconds <= 3600
        ):
            raise ValueError(
                "lease_seconds must be between 1 and 3600."
            )

        now = datetime.now(timezone.utc)

        # Recover expired leases. A claimed attempt already counts as an
        # attempt, so do not exceed the record's configured limit.
        self.collection.update_many(
            {
                "org_id": self.org_id,
                "status": "PROCESSING",
                "lease_until": {"$lte": now},
                "$expr": {
                    "$gte": ["$attempt_count", "$max_attempts"]
                },
            },
            {
                "$set": {
                    "status": "FAILED",
                    "error_code": "DELIVERY_ATTEMPTS_EXHAUSTED",
                    "lease_owner": None,
                    "lease_until": None,
                    "next_attempt_at": None,
                    "updated_at": now,
                }
            },
        )

        # Reclaim expired leases that still have attempts remaining.
        self.collection.update_many(
            {
                "org_id": self.org_id,
                "status": "PROCESSING",
                "lease_until": {"$lte": now},
                "$expr": {
                    "$lt": ["$attempt_count", "$max_attempts"]
                },
            },
            {
                "$set": {
                    "status": "RETRY",
                    "lease_owner": None,
                    "lease_until": None,
                    "next_attempt_at": now,
                    "error_code": "DELIVERY_LEASE_EXPIRED",
                    "updated_at": now,
                }
            },
        )

        lease_owner = str(uuid4())

        return self.collection.find_one_and_update(
            {
                "org_id": self.org_id,
                "status": {"$in": ["PENDING", "RETRY"]},
                "next_attempt_at": {"$lte": now},
                "$expr": {
                    "$lt": ["$attempt_count", "$max_attempts"]
                },
            },
            {
                "$set": {
                    "status": "PROCESSING",
                    "lease_owner": lease_owner,
                    "lease_until": now + timedelta(
                        seconds=lease_seconds
                    ),
                    "last_attempt_at": now,
                    "updated_at": now,
                },
                "$inc": {"attempt_count": 1},
            },
            sort=[
                ("next_attempt_at", ASCENDING),
                ("created_at", ASCENDING),
            ],
            return_document=ReturnDocument.AFTER,
        )

    def mark_sent(
        self,
        *,
        notification_id: ObjectId,
        lease_owner: str,
        delivery_reference: str | None,
    ) -> bool:
        """Mark delivery successful if the worker still owns the lease."""

        now = datetime.now(timezone.utc)

        result = self.collection.update_one(
            {
                "org_id": self.org_id,
                "_id": notification_id,
                "status": "PROCESSING",
                "lease_owner": lease_owner,
            },
            {
                "$set": {
                    "status": "SENT",
                    "delivery_reference": delivery_reference,
                    "error_code": None,
                    "lease_owner": None,
                    "lease_until": None,
                    "next_attempt_at": None,
                    "updated_at": now,
                }
            },
        )

        if result.matched_count == 0:
            raise NotificationLeaseLost(
                "Notification lease is no longer owned by this worker."
            )

        return True

    def mark_failed(
        self,
        *,
        notification_id: ObjectId,
        lease_owner: str,
        error_code: str,
        base_delay_seconds: int = 30,
        max_delay_seconds: int = 3600,
    ) -> str:
        """Record failure and schedule a bounded exponential retry."""

        if not isinstance(error_code, str) or not error_code.strip():
            raise ValueError("A safe error code is required.")

        if (
            not isinstance(base_delay_seconds, int)
            or isinstance(base_delay_seconds, bool)
            or not 1 <= base_delay_seconds <= 3600
        ):
            raise ValueError("Invalid base retry delay.")

        if (
            not isinstance(max_delay_seconds, int)
            or isinstance(max_delay_seconds, bool)
            or not base_delay_seconds <= max_delay_seconds <= 86400
        ):
            raise ValueError("Invalid maximum retry delay.")

        now = datetime.now(timezone.utc)

        document = self.collection.find_one({
            "org_id": self.org_id,
            "_id": notification_id,
            "status": "PROCESSING",
            "lease_owner": lease_owner,
        })

        if document is None:
            raise NotificationLeaseLost(
                "Notification lease is no longer owned by this worker."
            )

        attempts = document["attempt_count"]
        max_attempts = document["max_attempts"]

        if attempts >= max_attempts:
            status = "FAILED"
            next_attempt_at = None
        else:
            status = "RETRY"
            delay = min(
                base_delay_seconds * (2 ** (attempts - 1)),
                max_delay_seconds,
            )
            next_attempt_at = now + timedelta(seconds=delay)

        result = self.collection.update_one(
            {
                "org_id": self.org_id,
                "_id": notification_id,
                "status": "PROCESSING",
                "lease_owner": lease_owner,
            },
            {
                "$set": {
                    "status": status,
                    "error_code": error_code.strip()[:100],
                    "next_attempt_at": next_attempt_at,
                    "lease_owner": None,
                    "lease_until": None,
                    "updated_at": now,
                }
            },
        )

        if result.matched_count == 0:
            raise NotificationLeaseLost(
                "Notification lease is no longer owned by this worker."
            )

        return status
