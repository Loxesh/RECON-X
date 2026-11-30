
"""Strict schemas for approved notification handling."""

from enum import Enum

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class DeliveryStatus(str, Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"


class NotificationEvent(BaseModel):
    """Approved business event requiring notification."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    event_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    workflow_run_id: str = Field(min_length=1)

    @field_validator("event_id", "event_type", "job_id", "workflow_run_id")
    @classmethod
    def validate_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be blank.")
        return value


class RecipientPolicy(BaseModel):
    """Trusted recipient and channel restrictions."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    allowed_recipient_ids: tuple[str, ...] = Field(min_length=1)
    allowed_channels: tuple[str, ...] = Field(min_length=1)

    @field_validator(
        "allowed_recipient_ids",
        "allowed_channels",
        mode="before",
    )
    @classmethod
    def normalize_policy_lists(cls, value):
        if isinstance(value, list):
            return tuple(value)
        return value

    @field_validator("allowed_recipient_ids", "allowed_channels")
    @classmethod
    def validate_unique_nonblank(cls, values: tuple[str, ...]):
        if any(not value.strip() for value in values):
            raise ValueError("Policy values cannot be blank.")
        if len(set(values)) != len(values):
            raise ValueError("Policy values must be unique.")
        return values


class CommunicationAgentInput(BaseModel):
    """Notification request from the trusted orchestrator."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    event: NotificationEvent
    recipient_id: str = Field(min_length=1)
    channel: str = Field(min_length=1)
    recipient_policy: RecipientPolicy
    message_context: dict[str, str]
    idempotency_key: str = Field(min_length=1)

    @field_validator("recipient_id", "channel", "idempotency_key")
    @classmethod
    def validate_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be blank.")
        return value

    @field_validator("message_context")
    @classmethod
    def validate_message_context(cls, value: dict[str, str]):
        if not value:
            raise ValueError("Message context cannot be empty.")

        for key, item in value.items():
            if not key.strip() or not item.strip():
                raise ValueError(
                    "Message context keys and values cannot be blank."
                )
        return value

    @model_validator(mode="after")
    def validate_delivery_policy(self):
        if self.recipient_id not in self.recipient_policy.allowed_recipient_ids:
            raise ValueError("Recipient is not permitted by policy.")

        if self.channel not in self.recipient_policy.allowed_channels:
            raise ValueError("Delivery channel is not permitted by policy.")

        return self


class DeliveryToolInput(BaseModel):
    """Internal payload passed to the registered outbox tool."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    org_id: str = Field(min_length=1)
    event_id: str = Field(min_length=1)
    event_type: str = Field(min_length=1)
    job_id: str = Field(min_length=1)
    workflow_run_id: str = Field(min_length=1)
    recipient_id: str = Field(min_length=1)
    channel: str = Field(min_length=1)
    message_context: dict[str, str]
    idempotency_key: str = Field(min_length=1)

    @field_validator(
        "org_id",
        "event_id",
        "event_type",
        "job_id",
        "workflow_run_id",
        "recipient_id",
        "channel",
        "idempotency_key",
    )
    @classmethod
    def validate_nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Value cannot be blank.")
        return value


class DeliveryToolOutput(BaseModel):
    """Validated result from the notification outbox tool."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    status: DeliveryStatus
    delivery_reference: str | None = None
    error_code: str | None = None


class CommunicationAgentOutput(BaseModel):
    """Safe notification delivery result."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    event_id: str = Field(min_length=1)
    idempotency_key: str = Field(min_length=1)
    status: DeliveryStatus
    delivery_reference: str | None = None
    error_code: str | None = None
