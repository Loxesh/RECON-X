
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.repositories.notification_outbox import (
    NotificationLeaseLost,
    NotificationOutboxRepository,
)


@pytest.fixture
def collection():
    return MagicMock()


@pytest.fixture
def repository(collection):
    return NotificationOutboxRepository(
        collection=collection,
        org_id="org-1",
    )


def valid_enqueue_data():
    return {
        "idempotency_key": "notification-key-1",
        "event_id": "event-1",
        "event_type": "JOB_COMPLETED",
        "job_id": "job-1",
        "workflow_run_id": "run-1",
        "recipient_id": "user-1",
        "channel": "email",
        "message_context": {
            "message": "Job completed."
        },
    }


def claimed_notification():
    return {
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
        "attempt_count": 1,
        "max_attempts": 5,
    }


def test_repository_rejects_blank_organization(collection):
    with pytest.raises(ValueError):
        NotificationOutboxRepository(
            collection=collection,
            org_id=" ",
        )


def test_ensure_indexes_creates_required_indexes(repository, collection):
    repository.ensure_indexes()

    assert collection.create_index.call_count == 3

    calls = collection.create_index.call_args_list

    assert calls[0].kwargs["unique"] is True
    assert calls[0].kwargs["name"] == (
        "uq_notification_org_idempotency"
    )

    assert calls[1].kwargs["name"] == (
        "ix_notification_outbox_pending"
    )

    assert calls[2].kwargs["name"] == (
        "ix_notification_outbox_lease"
    )


def test_enqueue_creates_pending_notification(repository, collection):
    notification_id = ObjectId()
    collection.insert_one.return_value = SimpleNamespace(
        inserted_id=notification_id
    )

    document, created = repository.enqueue(**valid_enqueue_data())

    assert created is True
    assert document["_id"] == notification_id
    assert document["org_id"] == "org-1"
    assert document["status"] == "PENDING"
    assert document["attempt_count"] == 0
    assert document["max_attempts"] == 5
    assert document["lease_owner"] is None
    assert document["lease_until"] is None
    assert document["delivery_reference"] is None
    assert document["error_code"] is None
    assert document["schema_version"] == 1

    inserted = collection.insert_one.call_args.args[0]
    assert inserted["idempotency_key"] == "notification-key-1"


def test_enqueue_returns_existing_record_on_duplicate_key(
    repository,
    collection,
):
    existing = {
        "_id": ObjectId(),
        "org_id": "org-1",
        "idempotency_key": "notification-key-1",
        "status": "PENDING",
    }

    collection.insert_one.side_effect = DuplicateKeyError(
        "Duplicate key"
    )
    collection.find_one.return_value = existing

    document, created = repository.enqueue(**valid_enqueue_data())

    assert created is False
    assert document == existing

    query = collection.find_one.call_args.args[0]
    assert query["org_id"] == "org-1"
    assert query["idempotency_key"] == "notification-key-1"


def test_enqueue_reraises_duplicate_error_when_record_not_found(
    repository,
    collection,
):
    collection.insert_one.side_effect = DuplicateKeyError(
        "Duplicate key"
    )
    collection.find_one.return_value = None

    with pytest.raises(DuplicateKeyError):
        repository.enqueue(**valid_enqueue_data())


@pytest.mark.parametrize(
    "field,value",
    [
        ("idempotency_key", ""),
        ("event_id", ""),
        ("event_type", ""),
        ("job_id", ""),
        ("workflow_run_id", ""),
        ("recipient_id", ""),
        ("channel", ""),
    ],
)
def test_enqueue_rejects_blank_required_values(
    repository,
    field,
    value,
):
    payload = valid_enqueue_data()
    payload[field] = value

    with pytest.raises(ValueError):
        repository.enqueue(**payload)


@pytest.mark.parametrize("max_attempts", [0, 21, True, "5"])
def test_enqueue_rejects_invalid_max_attempts(
    repository,
    max_attempts,
):
    payload = valid_enqueue_data()
    payload["max_attempts"] = max_attempts

    with pytest.raises(ValueError):
        repository.enqueue(**payload)


@pytest.mark.parametrize(
    "message_context",
    [
        {},
        None,
        {"message": 123},
        {"": "invalid"},
        {"message": None},
    ],
)
def test_enqueue_rejects_invalid_message_context(
    repository,
    message_context,
):
    payload = valid_enqueue_data()
    payload["message_context"] = message_context

    with pytest.raises(ValueError):
        repository.enqueue(**payload)


def test_get_by_id_rejects_invalid_object_id(repository, collection):
    assert repository.get_by_id("invalid-id") is None
    collection.find_one.assert_not_called()


def test_get_by_id_is_tenant_scoped(repository, collection):
    notification_id = ObjectId()
    expected = {"_id": notification_id, "org_id": "org-1"}
    collection.find_one.return_value = expected

    result = repository.get_by_id(str(notification_id))

    assert result == expected

    query = collection.find_one.call_args.args[0]
    assert query == {
        "org_id": "org-1",
        "_id": notification_id,
    }


def test_claim_next_returns_claimed_notification(
    repository,
    collection,
):
    expected = claimed_notification()
    collection.find_one_and_update.return_value = expected

    result = repository.claim_next(lease_seconds=120)

    assert result == expected

    # Expired leases are checked for exhausted and remaining attempts.
    assert collection.update_many.call_count == 2

    query = collection.find_one_and_update.call_args.args[0]
    assert query["org_id"] == "org-1"
    assert query["status"] == {"$in": ["PENDING", "RETRY"]}

    update = collection.find_one_and_update.call_args.args[1]
    assert "$inc" in update
    assert update["$inc"]["attempt_count"] == 1
    assert update["$set"]["status"] == "PROCESSING"

    assert (
        collection.find_one_and_update.call_args.kwargs[
            "return_document"
        ]
        == ReturnDocument.AFTER
    )


def test_claim_next_returns_none_when_nothing_is_available(
    repository,
    collection,
):
    collection.find_one_and_update.return_value = None

    result = repository.claim_next()

    assert result is None


@pytest.mark.parametrize("lease_seconds", [0, 3601, True, "60"])
def test_claim_next_rejects_invalid_lease_duration(
    repository,
    lease_seconds,
):
    with pytest.raises(ValueError):
        repository.claim_next(lease_seconds=lease_seconds)


def test_mark_sent_updates_owned_notification(repository, collection):
    notification_id = ObjectId()
    collection.update_one.return_value = SimpleNamespace(
        matched_count=1
    )

    result = repository.mark_sent(
        notification_id=notification_id,
        lease_owner="worker-1",
        delivery_reference="provider-123",
    )

    assert result is True

    query = collection.update_one.call_args.args[0]
    assert query == {
        "org_id": "org-1",
        "_id": notification_id,
        "status": "PROCESSING",
        "lease_owner": "worker-1",
    }

    update = collection.update_one.call_args.args[1]
    assert update["$set"]["status"] == "SENT"
    assert update["$set"]["delivery_reference"] == "provider-123"
    assert update["$set"]["lease_owner"] is None
    assert update["$set"]["lease_until"] is None
    assert update["$set"]["next_attempt_at"] is None


def test_mark_sent_rejects_lost_lease(repository, collection):
    collection.update_one.return_value = SimpleNamespace(
        matched_count=0
    )

    with pytest.raises(NotificationLeaseLost):
        repository.mark_sent(
            notification_id=ObjectId(),
            lease_owner="old-worker",
            delivery_reference=None,
        )


def test_mark_failed_schedules_retry(repository, collection):
    notification_id = ObjectId()

    collection.find_one.return_value = {
        "_id": notification_id,
        "attempt_count": 2,
        "max_attempts": 5,
    }

    collection.update_one.return_value = SimpleNamespace(
        matched_count=1
    )

    status = repository.mark_failed(
        notification_id=notification_id,
        lease_owner="worker-1",
        error_code="DELIVERY_FAILED",
        base_delay_seconds=30,
        max_delay_seconds=3600,
    )

    assert status == "RETRY"

    query = collection.update_one.call_args.args[0]
    assert query["org_id"] == "org-1"
    assert query["_id"] == notification_id
    assert query["lease_owner"] == "worker-1"

    update = collection.update_one.call_args.args[1]
    assert update["$set"]["status"] == "RETRY"
    assert update["$set"]["error_code"] == "DELIVERY_FAILED"
    assert update["$set"]["lease_owner"] is None

    next_attempt = update["$set"]["next_attempt_at"]
    assert next_attempt is not None

    # Attempt 2 gives a 60-second delay with the default base.
    assert 55 <= (
        next_attempt - datetime.now(timezone.utc)
    ).total_seconds() <= 65


def test_mark_failed_marks_notification_failed_after_last_attempt(
    repository,
    collection,
):
    notification_id = ObjectId()

    collection.find_one.return_value = {
        "_id": notification_id,
        "attempt_count": 5,
        "max_attempts": 5,
    }

    collection.update_one.return_value = SimpleNamespace(
        matched_count=1
    )

    status = repository.mark_failed(
        notification_id=notification_id,
        lease_owner="worker-1",
        error_code="DELIVERY_FAILED",
    )

    assert status == "FAILED"

    update = collection.update_one.call_args.args[1]
    assert update["$set"]["status"] == "FAILED"
    assert update["$set"]["next_attempt_at"] is None


def test_mark_failed_rejects_lost_lease(repository, collection):
    collection.find_one.return_value = None

    with pytest.raises(NotificationLeaseLost):
        repository.mark_failed(
            notification_id=ObjectId(),
            lease_owner="worker-1",
            error_code="DELIVERY_FAILED",
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"error_code": ""},
        {"base_delay_seconds": 0},
        {"base_delay_seconds": 3601},
        {"max_delay_seconds": 0},
        {"base_delay_seconds": 60, "max_delay_seconds": 30},
    ],
)
def test_mark_failed_rejects_invalid_retry_parameters(
    repository,
    collection,
    kwargs,
):
    collection.find_one.return_value = {
        "attempt_count": 1,
        "max_attempts": 5,
    }

    with pytest.raises(ValueError):
        repository.mark_failed(
            notification_id=ObjectId(),
            lease_owner="worker-1",
            error_code=kwargs.get(
                "error_code",
                "DELIVERY_FAILED",
            ),
            base_delay_seconds=kwargs.get(
                "base_delay_seconds",
                30,
            ),
            max_delay_seconds=kwargs.get(
                "max_delay_seconds",
                3600,
            ),
        )


def test_mark_failed_rejects_concurrent_lease_loss(
    repository,
    collection,
):
    collection.find_one.return_value = {
        "attempt_count": 1,
        "max_attempts": 5,
    }

    collection.update_one.return_value = SimpleNamespace(
        matched_count=0
    )

    with pytest.raises(NotificationLeaseLost):
        repository.mark_failed(
            notification_id=ObjectId(),
            lease_owner="worker-1",
            error_code="DELIVERY_FAILED",
        )
